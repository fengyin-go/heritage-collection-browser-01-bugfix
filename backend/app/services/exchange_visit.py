"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ExchangeVisitService(BaseModuleService):
    MODULE = "exchange_visit"
    ENTITY = "访问记录"
    OPERATION_TERM = "确认记录"
    LIST_FIELDS = ["来访单位", "交流主题", "来访日期", "来访人数", "接待人员", "交流成果", "后续计划", "备注说明"]
    REQUIRED_FIELDS = ["来访单位", "交流主题", "来访日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已归档"]
    ACTION_RULES = {"确认记录": "已确认", "补充成果": "草稿", "归档记录": "已归档"}
    NEGATIVE_ACTIONS = []
