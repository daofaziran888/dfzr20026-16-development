"""业务路由汇总：换管签收工作流先注册，通用资源路由兜底 /api/{module}。"""
from __future__ import annotations

from app.routers import handoff, resource

# handoff 必须排在 resource 之前，确保 /api/handoff 工作流路径不被动态模块路径抢占。
ROUTERS = [handoff, resource]
