"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.elevator import ElevatorService
from app.services.plan import PlanService
from app.services.repair import RepairService
from app.services.part import PartService
from app.services.annual import AnnualService
from app.services.rescue import RescueService
from app.services.contract import ContractService
from app.services.dispatch import DispatchService
from app.services.endpoint import EndpointService
from app.services.route import RouteService
from app.services.lease import LeaseService
from app.services.retry import RetryService
from app.services.callback import CallbackService
from app.services.quota import QuotaService
from app.services.supervise import SuperviseService
from app.services.satisfy import SatisfyService
from app.services.blacklist import BlacklistService
from app.services.stats import StatsService
from app.services.audit import AuditService
from app.services.runtime import RuntimeService
from app.services.rectification import RectificationService
from app.services.handoff import HandoffService

SERVICES: dict[str, BaseModuleService] = {
    "elevator": ElevatorService(),
    "plan": PlanService(),
    "repair": RepairService(),
    "part": PartService(),
    "annual": AnnualService(),
    "rescue": RescueService(),
    "contract": ContractService(),
    "dispatch": DispatchService(),
    "endpoint": EndpointService(),
    "route": RouteService(),
    "lease": LeaseService(),
    "retry": RetryService(),
    "callback": CallbackService(),
    "quota": QuotaService(),
    "supervise": SuperviseService(),
    "satisfy": SatisfyService(),
    "blacklist": BlacklistService(),
    "stats": StatsService(),
    "audit": AuditService(),
    "runtime": RuntimeService(),
    "rectification": RectificationService(),
    "handoff": HandoffService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
