"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ResearchService(BaseModuleService):
    MODULE = "research"
    ENTITY = "研究成果"
    OPERATION_TERM = "审核立项"
    LIST_FIELDS = ["研究课题", "研究对象", "研究人员", "立项日期", "完成日期", "成果形式", "发表情况", "备注说明"]
    REQUIRED_FIELDS = ["研究课题", "研究对象", "研究人员"]
    STATUS_ORDER = ["草稿", "待审核", "已立项", "已结题"]
    ACTION_RULES = {"审核立项": "已立项", "退回修改": "草稿", "结题归档": "已结题"}
    NEGATIVE_ACTIONS = []
