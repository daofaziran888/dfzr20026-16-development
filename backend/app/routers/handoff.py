"""换管签收工作流接口：申请绑定设备、新单位签收、值班员监察复查与补件办理。

路径统一挂在 /api/handoff 下，与通用资源接口 /api/{module} 区分；
GET /api/handoff、GET /api/rectification 仍由通用资源接口提供列表与筛选。
"""
from __future__ import annotations

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from app.schemas import ActionResult
from app.services.handoff import HANDOFF_MODES, HandoffService
from app.services.rectification import RectificationService
from app.store import store

router = APIRouter(prefix="/api/handoff", tags=["换管签收"])

handoff_service = HandoffService()
rectification_service = RectificationService()


class HandoffApplyRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)
    elevator_code: str = Field(alias="电梯编号", min_length=1, description="换管申请先绑定选中的设备")
    new_unit: str = Field(alias="新使用单位", min_length=1)
    item_ids: list[int] = Field(alias="关联整改", default_factory=list,
                                description="只允许明确选中的、该电梯的未结整改")
    mode: str = Field(alias="补件处理方式", description=f"{'/'.join(HANDOFF_MODES)}")
    applicant: str = Field(alias="申请人", min_length=1)
    remark: str | None = Field(alias="申请说明", default=None)


class SignRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)
    unit: str = Field(alias="签收单位", min_length=1)
    signer: str = Field(alias="签收人", min_length=1)
    mode: str | None = Field(alias="补件处理方式", default=None)


class RecheckRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)
    officer: str = Field(alias="值班员", min_length=1)
    conclusion: str = Field(alias="复查结论", min_length=1, description="通过/不通过")
    note: str = Field(alias="复查说明", default="")


class MaterialRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)
    unit: str = Field(alias="办理单位", min_length=1)
    summary: str = Field(alias="材料说明", min_length=1)
    material_code: str | None = Field(alias="资料编号", default=None)


class VerifyRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)
    unit: str = Field(alias="验收单位", min_length=1)
    conclusion: str = Field(alias="验收结论", min_length=1, description="合格/不合格")


class CloseRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)
    unit: str = Field(alias="结案单位", min_length=1)


# ------------------------------------------------------------------ 换管申请
@router.post("/applications", response_model=ActionResult)
def create_application(payload: HandoffApplyRequest) -> ActionResult:
    """换管申请：先绑定选中的电梯，再勾选该电梯的未结整改作为交接清单。"""
    hand = handoff_service.apply(
        elevator_code=payload.elevator_code,
        new_unit=payload.new_unit,
        item_ids=payload.item_ids,
        mode=payload.mode,
        applicant=payload.applicant,
        remark=payload.remark or "",
    )
    return ActionResult(ok=True, message="换管申请已提交，等待新单位签收", entry=hand)


@router.get("/applications")
def list_applications(status: str | None = Query(default=None)) -> list[dict]:
    rows = list(store.rows("handoff"))
    if status:
        rows = [row for row in rows if row.get("状态") == status]
    return rows


@router.get("/applications/{hand_id}")
def get_application(hand_id: int) -> dict:
    return handoff_service.require_handoff(hand_id)


# ------------------------------------------------------------------ 签收
@router.post("/applications/{hand_id}/sign", response_model=ActionResult)
def sign_application(hand_id: int, payload: SignRequest) -> ActionResult:
    hand = handoff_service.sign(
        hand_id=hand_id, unit=payload.unit, signer=payload.signer, mode=payload.mode
    )
    if hand.get("重复签收"):
        return ActionResult(
            ok=True,
            message=f"换管单已交割，重复签收仅返回同一份回执 {hand['签收回执编号']}，未产生新的未结整改",
            entry=hand,
        )
    return ActionResult(
        ok=True,
        message=f"换管签收生效，回执编号 {hand['签收回执编号']}，整改归属已按交接清单更新",
        entry=hand,
    )


@router.get("/receipts/{receipt_no}")
def get_receipt(receipt_no: str) -> dict:
    """凭签收回执查询交接清单、验证责任与复查结论。"""
    return handoff_service.by_receipt(receipt_no)


# ------------------------------------------------------------------ 监察复查
@router.post("/receipts/{receipt_no}/recheck", response_model=ActionResult)
def recheck_by_receipt(receipt_no: str, payload: RecheckRequest) -> ActionResult:
    """值班员在监察接口凭换管签收回执提交复查，按实际接管范围确认补件验证责任。"""
    hand = handoff_service.recheck(
        receipt_no=receipt_no,
        officer=payload.officer,
        conclusion=payload.conclusion,
        note=payload.note,
    )
    return ActionResult(ok=True, message=f"监察复查已提交，结论：{hand['复查结论']}", entry=hand)


# ------------------------------------------------------------------ 补件办理
@router.post("/rectifications/{item_id}/materials", response_model=ActionResult)
def submit_material(item_id: int, payload: MaterialRequest) -> ActionResult:
    """登记补件；签收后的补交记录归到实际接办成员（当前归属单位）。"""
    item = rectification_service.submit_material(
        item_id=item_id, unit=payload.unit,
        summary=payload.summary, material_code=payload.material_code,
    )
    return ActionResult(ok=True, message="补件已登记，等待验收", entry=item)


@router.post("/rectifications/{item_id}/materials/{material_code}/verify",
             response_model=ActionResult)
def verify_material(item_id: int, material_code: str, payload: VerifyRequest) -> ActionResult:
    """验收补件并明确合格确认单位。"""
    item = rectification_service.verify_material(
        item_id=item_id, material_code=material_code,
        unit=payload.unit, conclusion=payload.conclusion,
    )
    return ActionResult(ok=True, message=f"补件 {material_code} 验收结论已记录", entry=item)


@router.post("/rectifications/{item_id}/close", response_model=ActionResult)
def close_rectification(item_id: int, payload: CloseRequest) -> ActionResult:
    """结案：已经换管后，当前结案权只归一个单位（当前归属单位）。"""
    item = rectification_service.close_case(item_id=item_id, unit=payload.unit)
    return ActionResult(ok=True, message="整改已结案", entry=item)


@router.get("/rectifications/submitted")
def list_submitted(unit: str = Query(..., description="原提交单位")) -> list[dict]:
    """原单位查阅自己提交过的全部资料（含已交割的），只读、不影响新办事项。"""
    return rectification_service.submitted_by(unit)
