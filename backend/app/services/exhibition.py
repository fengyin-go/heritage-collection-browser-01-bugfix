"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ExhibitionService(BaseModuleService):
    MODULE = "exhibition"
    ENTITY = "展演计划"
    OPERATION_TERM = "审批展演"
    LIST_FIELDS = ["展演名称", "参展项目", "举办日期", "举办场地", "观展人数", "媒体报道", "展演状态", "备注说明"]
    REQUIRED_FIELDS = ["展演名称", "参展项目", "举办日期"]
    STATUS_ORDER = ["草稿", "待审批", "已批准", "已闭幕"]
    ACTION_RULES = {"审批展演": "已批准", "调整方案": "待审批", "闭幕总结": "已闭幕"}
    NEGATIVE_ACTIONS = []
