"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EvaluationService(BaseModuleService):
    MODULE = "evaluation"
    ENTITY = "评估记录"
    OPERATION_TERM = "签认结论"
    LIST_FIELDS = ["评估对象", "评估指标", "评估得分", "评估结论", "评估日期", "评估人员", "整改要求", "备注说明"]
    REQUIRED_FIELDS = ["评估对象", "评估指标", "评估得分"]
    STATUS_ORDER = ["草稿", "待签认", "已签认", "已整改"]
    ACTION_RULES = {"签认结论": "已签认", "申诉反馈": "待签认", "提交整改": "已整改"}
    NEGATIVE_ACTIONS = []
