"""整改/补件领域服务：按梯维护整改归属、补件材料与结案权。

换管签收生效后，整改的「归属单位」随交接清单转移，但原编号与原提交单位
保持不变，已办材料始终可以按原号追溯到原提交单位。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import HTTPException

from app.services.base import BaseModuleService
from app.store import store

# 整改生命周期状态
OPEN_STATUSES = ("整改中",)
CLOSED_STATUS = "已结案"
# 补件材料状态
MAT_PENDING = "待验"
MAT_PASS = "合格"
MAT_FAIL = "不合格"


class RectificationService(BaseModuleService):
    MODULE = "rectification"
    ENTITY = "整改单"
    OPERATION_TERM = "登记整改"
    LIST_FIELDS = [
        "整改编号", "电梯编号", "来源编号", "来源类型", "整改要求", "整改期限",
        "归属单位", "原提交单位", "当前材料状态", "材料验证方", "结案单位",
    ]
    REQUIRED_FIELDS = ["电梯编号", "来源编号", "整改要求", "归属单位"]
    STATUS_ORDER = ["整改中", "已结案"]
    # 通用动作仅保留结案，补件登记与验证走换管工作流的专用接口。
    ACTION_RULES = {"结案": "已结案"}
    NEGATIVE_ACTIONS: list[str] = []

    # ------------------------------------------------------------------ 登记
    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing
        rows = store.rows(self.MODULE)
        owner = str(values["归属单位"]).strip()
        entry = {
            "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
            "整改编号": values.get("整改编号")
            or f"RECT-{datetime.now().strftime('%Y%m%d')}-{len(rows) + 1:03d}",
            "status": "整改中",
            "pending": True,
            "abnormal": True,
            "来源类型": values.get("来源类型", "监察整改"),
            "整改期限": values.get("整改期限", ""),
            "归属单位": owner,
            "原提交单位": owner,
            "当前材料状态": "待补交",
            "材料验证方": "",
            "结案单位": "",
            "材料记录": [],
        }
        entry.update({field: values.get(field) for field in self.LIST_FIELDS if field in values})
        rows.append(entry)
        return entry, []

    # ------------------------------------------------------------------ 查询
    def open_items_for(self, elevator_code: str) -> list[dict[str, Any]]:
        """该电梯当前未结整改；同址另一台电梯的事项不会混入。"""
        return [
            row for row in store.rows(self.MODULE)
            if row.get("电梯编号") == elevator_code and row.get("status") in OPEN_STATUSES
        ]

    def require_item(self, item_id: int) -> dict[str, Any]:
        item = store.find(self.MODULE, item_id)
        if item is None:
            raise HTTPException(404, detail=f"整改单 {item_id} 不存在或已归档")
        return item

    def require_open_item(self, item_id: int) -> dict[str, Any]:
        item = self.require_item(item_id)
        if item.get("status") not in OPEN_STATUSES:
            raise HTTPException(409, detail=f"整改单 {item_id} 已结案，不能再办理")
        return item

    def require_owner(self, item: dict[str, Any], unit: str) -> None:
        """只有当前归属单位可以办理；旧单位交割后对新办事项无改动权限。"""
        if item.get("归属单位") != unit:
            raise HTTPException(
                403,
                detail=f"整改单 {item['id']} 当前归属「{item.get('归属单位')}」，"
                       f"「{unit}」无权改动；可在原号资料中查询本单位历史提交",
            )

    def submitted_by(self, unit: str) -> list[dict[str, Any]]:
        """原单位视角：自己提交过的资料全部可查，交割后也不收回查阅权。"""
        return [
            row for row in store.rows(self.MODULE)
            if row.get("原提交单位") == unit
        ]

    def material_by_code(self, material_code: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
        for item in store.rows(self.MODULE):
            for material in item.get("材料记录", []):
                if material.get("资料编号") == material_code:
                    return item, material
        return None

    # ------------------------------------------------------------------ 办理
    def submit_material(
        self, item_id: int, unit: str, summary: str, material_code: str | None = None
    ) -> dict[str, Any]:
        """登记补件：签收后的补交记录归到实际接办成员（当前归属单位）。"""
        with store.edit(self.MODULE):
            item = self.require_open_item(item_id)
            self.require_owner(item, unit)
            code = material_code or f"MAT-{datetime.now().strftime('%Y%m%d%H%M%S')}-{item['id']}"
            if any(m.get("资料编号") == code for m in item["材料记录"]):
                raise HTTPException(409, detail=f"资料编号 {code} 已存在，重复登记被拒绝")
            material = {
                "资料编号": code,
                "提交单位": unit,
                "提交时间": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "材料说明": summary,
                "材料状态": MAT_PENDING,
                "验收单位": "",
                "验收时间": "",
                "验收结论": "",
                # 补交归属跟随当前实际接办单位
                "补交归属": item["归属单位"],
            }
            item["材料记录"].append(material)
            item["当前材料状态"] = "待验补件"
            item["材料验证方"] = item.get("材料验证方") or ""
            item["pending"] = True
            item["abnormal"] = True
            return item

    def verify_material(
        self, item_id: int, material_code: str, unit: str, conclusion: str
    ) -> dict[str, Any]:
        """验收补件：合格/不合格结论由当前归属单位（或交接清单指定的验证方）给出。"""
        with store.edit(self.MODULE):
            item = self.require_open_item(item_id)
            self.require_owner(item, unit)
            material = next(
                (m for m in item.get("材料记录", []) if m.get("资料编号") == material_code), None
            )
            if material is None:
                raise HTTPException(404, detail=f"资料 {material_code} 不在整改单 {item_id} 下")
            if material["材料状态"] != MAT_PENDING:
                raise HTTPException(409, detail=f"资料 {material_code} 已{material['材料状态']}，不能重复验收")
            verdict = MAT_PASS if conclusion.strip() in ("合格", MAT_PASS) else MAT_FAIL
            material.update({
                "材料状态": verdict,
                "验收单位": unit,
                "验收时间": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "验收结论": conclusion.strip(),
            })
            states = [m["材料状态"] for m in item["材料记录"]]
            if states and all(state == MAT_PASS for state in states):
                item["当前材料状态"] = "合格"
            elif any(state == MAT_FAIL for state in states):
                item["当前材料状态"] = "不合格待重交"
            else:
                item["当前材料状态"] = "待验补件"
            item["材料验证方"] = unit
            return item

    def close_case(self, item_id: int, unit: str) -> dict[str, Any]:
        """结案权只归当前归属单位，且全部材料合格后才能结案。"""
        with store.edit(self.MODULE):
            item = self.require_open_item(item_id)
            self.require_owner(item, unit)
            materials = item.get("材料记录", [])
            if not materials or any(m["材料状态"] != MAT_PASS for m in materials):
                raise HTTPException(409, detail="尚有未验收或不合格补件，不具备结案条件")
            item["status"] = CLOSED_STATUS
            item["pending"] = False
            item["abnormal"] = False
            item["当前材料状态"] = "合格"
            item["结案单位"] = unit
            return item
