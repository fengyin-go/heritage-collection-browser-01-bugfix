"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GrantApplyService(BaseModuleService):
    MODULE = "grant_apply"
    ENTITY = "申报单"
    OPERATION_TERM = "审批拨付"
    LIST_FIELDS = ["申报项目", "申报主体", "申请金额", "资金用途", "申报日期", "审批进度", "拨付情况", "备注说明"]
    REQUIRED_FIELDS = ["申报项目", "申报主体", "申请金额"]
    STATUS_ORDER = ["草稿", "待审批", "已批准", "已拨付"]
    ACTION_RULES = {"审批拨付": "已批准", "退回补充": "草稿", "执行拨付": "已拨付"}
    NEGATIVE_ACTIONS = []
