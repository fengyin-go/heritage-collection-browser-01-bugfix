"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TeachingActivityService(BaseModuleService):
    MODULE = "teaching_activity"
    ENTITY = "活动记录"
    OPERATION_TERM = "审核记录"
    LIST_FIELDS = ["活动主题", "主讲传承人", "参训人数", "活动日期", "活动地点", "教学内容", "成果形式", "备注说明"]
    REQUIRED_FIELDS = ["活动主题", "主讲传承人", "参训人数"]
    STATUS_ORDER = ["草稿", "待审核", "已审核", "已归档"]
    ACTION_RULES = {"审核记录": "已审核", "退回重填": "草稿", "归档记录": "已归档"}
    NEGATIVE_ACTIONS = []
