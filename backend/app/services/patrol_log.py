"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PatrolLogService(BaseModuleService):
    MODULE = "patrol_log"
    ENTITY = "巡查记录"
    OPERATION_TERM = "签认巡查"
    LIST_FIELDS = ["巡查区域", "巡查项目", "巡查日期", "巡查人员", "发现问题", "处置措施", "复查状态", "备注说明"]
    REQUIRED_FIELDS = ["巡查区域", "巡查项目", "巡查日期"]
    STATUS_ORDER = ["草稿", "待签认", "已签认", "已整改"]
    ACTION_RULES = {"签认巡查": "已签认", "申请复查": "待签认", "提交整改": "已整改"}
    NEGATIVE_ACTIONS = []
