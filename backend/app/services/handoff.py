"""换管签收领域服务：按梯确定整改归属，并把交接过程沉淀为可复查的回执。

工作流：换管申请（绑定选中电梯与未结整改）→ 新单位签收 → 值班员监察复查。
所有跨模块变更在同一个 store 事务内完成，签收要么整体生效，要么整体不生效。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import HTTPException

from app.services.base import BaseModuleService
from app.services.rectification import MAT_PASS, MAT_PENDING
from app.store import store

WAIT_SIGN = "待签收"
SIGNED = "已签收"
RECHECKED = "已复查"

MODE_VERIFY_FIRST = "先验后交"
MODE_TAKE_OVER = "接件待验"
HANDOFF_MODES = (MODE_VERIFY_FIRST, MODE_TAKE_OVER)


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class HandoffService(BaseModuleService):
    MODULE = "handoff"
    ENTITY = "换管单"
    OPERATION_TERM = "提交换管申请"
    LIST_FIELDS = [
        "换管编号", "电梯编号", "安装地址", "原使用单位", "新使用单位",
        "状态", "补件处理方式", "签收回执编号", "签收时间",
    ]
    REQUIRED_FIELDS = ["电梯编号", "新使用单位"]
    STATUS_ORDER = [WAIT_SIGN, SIGNED, RECHECKED]
    ACTION_RULES: dict[str, str] = {}
    NEGATIVE_ACTIONS: list[str] = []

    TRANSACTION_MODULES = ("handoff", "elevator", "rectification", "supervise", "audit")

    # ------------------------------------------------------------------ 查询
    def require_handoff(self, hand_id: int) -> dict[str, Any]:
        hand = store.find(self.MODULE, hand_id)
        if hand is None:
            raise HTTPException(404, detail=f"换管单 {hand_id} 不存在或已归档")
        return hand

    def by_receipt(self, receipt_no: str) -> dict[str, Any]:
        hand = next(
            (row for row in store.rows(self.MODULE) if row.get("签收回执编号") == receipt_no),
            None,
        )
        if hand is None:
            raise HTTPException(404, detail=f"签收回执 {receipt_no} 不存在")
        return hand

    def _snapshot_items(self, item_ids: list[int]) -> list[dict[str, Any]]:
        linked: list[dict[str, Any]] = []
        for item_id in dict.fromkeys(item_ids):
            item = store.find("rectification", item_id)
            if item is None:
                raise HTTPException(404, detail=f"整改单 {item_id} 不存在，不能纳入交接清单")
            linked.append(item)
        return linked

    # ------------------------------------------------------------------ 申请
    def apply(
        self,
        elevator_code: str,
        new_unit: str,
        item_ids: list[int],
        mode: str,
        applicant: str,
        remark: str,
    ) -> dict[str, Any]:
        if mode not in HANDOFF_MODES:
            raise HTTPException(422, detail=f"补件处理方式必须是 {HANDOFF_MODES[0]} 或 {HANDOFF_MODES[1]}")
        with store.edit_many(self.TRANSACTION_MODULES):
            elevator = next(
                (row for row in store.rows("elevator") if row.get("注册代码") == elevator_code),
                None,
            )
            if elevator is None:
                raise HTTPException(404, detail=f"电梯 {elevator_code} 不存在，换管申请必须先绑定设备")
            old_unit = elevator.get("使用单位")
            if new_unit == old_unit:
                raise HTTPException(409, detail="新使用单位与当前使用单位相同，无需换管")

            # 同一电梯同一新单位只允许一笔在途换管，防止重复未结事项。
            for row in store.rows(self.MODULE):
                if (row.get("电梯编号") == elevator_code
                        and row.get("新使用单位") == new_unit
                        and row.get("状态") in (WAIT_SIGN, SIGNED)):
                    raise HTTPException(409, detail=f"该电梯对「{new_unit}」已有在途换管单 {row['换管编号']}")

            linked = self._snapshot_items(item_ids)
            same_site_others: list[dict[str, Any]] = []
            for item in linked:
                # 只能交接明确选中的电梯：同址另一台的事项禁止搭车。
                if item.get("电梯编号") != elevator_code:
                    other = next(
                        (e for e in store.rows("elevator")
                         if e.get("注册代码") == item.get("电梯编号")),
                        {},
                    )
                    raise HTTPException(
                        409,
                        detail=f"整改单 {item['整改编号']} 属于电梯 {item['电梯编号']}"
                               f"（{other.get('安装地址', '同址另一台')}），不能随 {elevator_code} 一起转移；"
                               "交接只按明确选中的电梯办理",
                    )
                if item.get("status") not in ("整改中",):
                    raise HTTPException(409, detail=f"整改单 {item['整改编号']} 已结案，不在交接范围")

            # 同址其他电梯的未结整改只做提示，绝不并入交接清单。
            for other in store.rows("elevator"):
                if other.get("安装地址") == elevator.get("安装地址") \
                        and other.get("注册代码") != elevator_code:
                    same_site_others.extend(
                        {"整改编号": it["整改编号"], "电梯编号": it["电梯编号"]}
                        for it in store.rows("rectification")
                        if it.get("电梯编号") == other["注册代码"] and it.get("status") == "整改中"
                    )

            rows = store.rows(self.MODULE)
            hand = {
                "id": max((int(r.get("id", 0)) for r in rows), default=0) + 1,
                "换管编号": f"HG-{datetime.now().strftime('%Y%m%d')}-{len(rows) + 1:03d}",
                "电梯编号": elevator_code,
                "安装地址": elevator.get("安装地址"),
                "原使用单位": old_unit,
                "新使用单位": new_unit,
                "关联整改": [
                    {"整改id": it["id"], "整改编号": it["整改编号"], "来源编号": it["来源编号"]}
                    for it in linked
                ],
                "同址不随转": same_site_others,
                "补件处理方式": mode,
                "状态": WAIT_SIGN,
                "status": WAIT_SIGN,
                "pending": True,
                "abnormal": False,
                "申请人": applicant,
                "申请时间": _now(),
                "申请说明": remark,
                "签收人": "",
                "签收时间": "",
                "签收回执编号": "",
                "验证责任": {},
                "接管范围": "",
                "复查值班员": "",
                "复查时间": "",
                "复查结论": "",
                "复查说明": "",
            }
            rows.append(hand)
            self._audit(f"换管申请 {hand['换管编号']}", applicant,
                        f"电梯 {elevator_code} 申请由「{old_unit}」换管至「{new_unit}」，"
                        f"纳入未结整改 {len(linked)} 项，处理方式：{mode}")
            return hand

    # ------------------------------------------------------------------ 签收
    def sign(
        self, hand_id: int, unit: str, signer: str, mode: str | None = None
    ) -> dict[str, Any]:
        with store.edit_many(self.TRANSACTION_MODULES):
            hand = self.require_handoff(hand_id)

            # 重复签收幂等：只返回同一份确认，不产生重复未结整改。
            if hand["状态"] in (SIGNED, RECHECKED):
                if hand["新使用单位"] != unit:
                    raise HTTPException(403, detail="该换管单已交割，仅新使用单位可查收回执")
                hand["重复签收"] = True
                return hand

            if hand["状态"] != WAIT_SIGN:
                raise HTTPException(409, detail=f"换管单状态为{hand['状态']}，不能签收")
            if hand["新使用单位"] != unit:
                raise HTTPException(403, detail="只有申请中指定的新使用单位可以签收")
            chosen_mode = mode or hand["补件处理方式"]
            if chosen_mode not in HANDOFF_MODES:
                raise HTTPException(422, detail=f"补件处理方式必须是 {HANDOFF_MODES[0]} 或 {HANDOFF_MODES[1]}")
            hand["补件处理方式"] = chosen_mode

            elevator = next(
                (e for e in store.rows("elevator") if e.get("注册代码") == hand["电梯编号"]),
                None,
            )
            if elevator is None:
                raise HTTPException(404, detail=f"电梯 {hand['电梯编号']} 档案缺失，交割中止")

            rect_rows = store.rows("rectification")
            duties: dict[str, str] = {}
            transferred: list[str] = []
            for link in hand["关联整改"]:
                item = next((r for r in rect_rows if r["id"] == link["整改id"]), None)
                if item is None or item.get("status") != "整改中":
                    continue
                pending_materials = [
                    m for m in item.get("材料记录", []) if m["材料状态"] == MAT_PENDING
                ]
                if chosen_mode == MODE_VERIFY_FIRST and pending_materials:
                    codes = "、".join(m["资料编号"] for m in pending_materials)
                    raise HTTPException(
                        409,
                        detail=f"整改单 {item['整改编号']} 尚有未验补件（{codes}）；"
                        "先验后交须由原单位验收合格后再交割，或改用接件待验",
                    )
                # 归属按梯转移；原编号与原提交单位保持不变。
                item["归属单位"] = hand["新使用单位"]
                for material in item.get("材料记录", []):
                    if material["材料状态"] == MAT_PENDING:
                        # 接件待验：明确后续由新单位确认合格。
                        material["补交归属"] = hand["新使用单位"]
                        duties[item["整改编号"]] = hand["新使用单位"]
                    else:
                        duties[item["整改编号"]] = material.get("验收单位") or hand["原使用单位"]
                if not item.get("材料记录"):
                    duties[item["整改编号"]] = hand["新使用单位"]
                transferred.append(item["整改编号"])

            if chosen_mode == MODE_TAKE_OVER:
                hand["接管范围"] = "新单位接走未验补件，验证合格确认责任归新单位"
            else:
                hand["接管范围"] = "原单位已完成补件验收，新单位接管后续整改与结案"
            hand["验证责任"] = duties
            hand["状态"] = SIGNED
            hand["status"] = SIGNED
            hand["pending"] = False
            hand["签收人"] = signer
            hand["签收时间"] = _now()
            hand["签收回执编号"] = f"HZ-{datetime.now().strftime('%Y%m%d')}-{hand['id']:04d}"
            hand["重复签收"] = False

            # 电梯档案使用单位随签收生效。
            elevator["使用单位"] = hand["新使用单位"]

            self._audit(
                f"换管签收 {hand['换管编号']}", signer,
                f"电梯 {hand['电梯编号']} 交割给「{hand['新使用单位']}」，"
                f"回执 {hand['签收回执编号']}，转移整改 {len(transferred)} 项："
                f"{'、'.join(transferred) if transferred else '无'}",
            )
            return hand

    # ------------------------------------------------------------------ 复查
    def recheck(
        self, receipt_no: str, officer: str, conclusion: str, note: str
    ) -> dict[str, Any]:
        """值班员在监察接口凭签收回执提交复查，按实际接管范围确认验证责任。"""
        with store.edit_many(self.TRANSACTION_MODULES):
            hand = self.by_receipt(receipt_no)
            if hand["状态"] not in (SIGNED, RECHECKED):
                raise HTTPException(409, detail="换管单尚未签收，监察复查缺少有效回执")

            rect_rows = store.rows("rectification")
            pending: list[dict[str, str]] = []
            accepted_by_old: list[dict[str, str]] = []
            new_unit_duty: list[dict[str, str]] = []
            for link in hand["关联整改"]:
                item = next((r for r in rect_rows if r["id"] == link["整改id"]), None)
                if item is None:
                    continue
                for material in item.get("材料记录", []):
                    info = {"整改编号": item["整改编号"], "资料编号": material["资料编号"]}
                    if material["材料状态"] == MAT_PENDING:
                        pending.append(info | {"责任单位": hand["验证责任"].get(item["整改编号"], "")})
                    elif material.get("验收单位") == hand["原使用单位"]:
                        # 原单位先验签：复查直接使用那次已受理补件。
                        accepted_by_old.append(info | {"验收单位": material["验收单位"]})
                    else:
                        new_unit_duty.append(info | {"验收单位": material.get("验收单位", "")})

            if conclusion == "通过" and pending:
                raise HTTPException(
                    409,
                    detail="仍有补件未完成验证，复查不能通过："
                    + "、".join(f"{p['资料编号']}（责任：{p['责任单位']}）" for p in pending),
                )

            hand["复查值班员"] = officer
            hand["复查时间"] = _now()
            hand["复查结论"] = conclusion
            hand["复查说明"] = note
            hand["状态"] = RECHECKED
            hand["status"] = RECHECKED
            hand["pending"] = False

            supervise_rows = store.rows("supervise")
            supervise_rows.append({
                "id": max((int(r.get("id", 0)) for r in supervise_rows), default=0) + 1,
                "status": "已确认",
                "pending": False,
                "abnormal": False,
                "任务编号": f"SUP-HG-{hand['id']:04d}",
                "监察对象": hand["新使用单位"],
                "监察内容": f"换管签收复查（电梯 {hand['电梯编号']}）",
                "监察人员": officer,
                "监察日期": datetime.now().strftime("%Y-%m-%d"),
                "监察结论": conclusion,
                "整改要求": note,
                "关联回执": receipt_no,
                "原单位已受理补件": accepted_by_old,
                "新单位验证补件": new_unit_duty,
                "待验补件": pending,
            })
            self._audit(
                f"监察复查 {receipt_no}", officer,
                f"复查结论：{conclusion}；原单位已受理 {len(accepted_by_old)} 份，"
                f"新单位验证 {len(new_unit_duty)} 份，待验 {len(pending)} 份",
            )
            return hand

    # ------------------------------------------------------------------ 辅助
    def _audit(self, target: str, operator: str, detail: str) -> None:
        rows = store.rows("audit")
        rows.append({
            "id": max((int(r.get("id", 0)) for r in rows), default=0) + 1,
            "status": "已确认",
            "pending": False,
            "abnormal": False,
            "操作时间": _now(),
            "操作端": "换管签收接口",
            "操作类型": "换管监察",
            "操作对象": target,
            "详情": detail,
            "操作人": operator,
            "结果": "成功",
        })
