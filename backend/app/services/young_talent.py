"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class YoungTalentService(BaseModuleService):
    MODULE = "young_talent"
    ENTITY = "学员"
    OPERATION_TERM = "审核考核"
    LIST_FIELDS = ["学员姓名", "学习项目", "指导教师", "入学日期", "学习进度", "考核结果", "结业状态", "备注说明"]
    REQUIRED_FIELDS = ["学员姓名", "学习项目", "指导教师"]
    STATUS_ORDER = ["草稿", "学习中", "待考核", "已结业"]
    ACTION_RULES = {"审核考核": "已结业", "延期学习": "学习中", "结业颁证": "已结业"}
    NEGATIVE_ACTIONS = []
