"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SiteProtectionService(BaseModuleService):
    MODULE = "site_protection"
    ENTITY = "区域记录"
    OPERATION_TERM = "确认划定"
    LIST_FIELDS = ["区域名称", "覆盖村寨", "核心技艺", "保护措施", "管理单位", "划定日期", "巡查频率", "备注说明"]
    REQUIRED_FIELDS = ["区域名称", "覆盖村寨", "核心技艺"]
    STATUS_ORDER = ["草稿", "待确认", "已划定", "已调整"]
    ACTION_RULES = {"确认划定": "已划定", "调整范围": "待确认", "解除保护": "已调整"}
    NEGATIVE_ACTIONS = []
