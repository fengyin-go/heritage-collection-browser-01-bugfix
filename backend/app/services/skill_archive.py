"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SkillArchiveService(BaseModuleService):
    MODULE = "skill_archive"
    ENTITY = "建档记录"
    OPERATION_TERM = "审核归档"
    LIST_FIELDS = ["技艺名称", "所属项目", "记录形式", "采集人员", "采集日期", "存储介质", "档案状态", "备注说明"]
    REQUIRED_FIELDS = ["技艺名称", "所属项目", "记录形式"]
    STATUS_ORDER = ["草稿", "待审核", "已归档", "已借出"]
    ACTION_RULES = {"审核归档": "已归档", "退回重采": "草稿", "办理借阅": "已借出"}
    NEGATIVE_ACTIONS = []
