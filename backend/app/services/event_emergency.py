"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EventEmergencyService(BaseModuleService):
    MODULE = "event_emergency"
    ENTITY = "应对记录"
    OPERATION_TERM = "审核处置"
    LIST_FIELDS = ["涉及项目", "突发事件", "发生时间", "影响范围", "应对措施", "处置人员", "恢复进度", "备注说明"]
    REQUIRED_FIELDS = ["涉及项目", "突发事件", "发生时间"]
    STATUS_ORDER = ["草稿", "待审核", "已处置", "已恢复"]
    ACTION_RULES = {"审核处置": "已处置", "追加资源": "待审核", "确认恢复": "已恢复"}
    NEGATIVE_ACTIONS = []
