"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class InternationService(BaseModuleService):
    MODULE = "internation"
    ENTITY = "合作记录"
    OPERATION_TERM = "审批合作"
    LIST_FIELDS = ["合作方", "合作主题", "合作形式", "签约日期", "执行进度", "中方牵头", "合作成果", "备注说明"]
    REQUIRED_FIELDS = ["合作方", "合作主题", "合作形式"]
    STATUS_ORDER = ["草稿", "待审批", "已签约", "已完成"]
    ACTION_RULES = {"审批合作": "已签约", "终止合作": "草稿", "完成归档": "已完成"}
    NEGATIVE_ACTIONS = []
