"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class InheritorService(BaseModuleService):
    MODULE = "inheritor"
    ENTITY = "传承人"
    OPERATION_TERM = "审核认定"
    LIST_FIELDS = ["姓名", "传承项目", "认定级别", "师承关系", "出生年份", "联系方式", "传承状态", "备注说明"]
    REQUIRED_FIELDS = ["姓名", "传承项目", "认定级别"]
    STATUS_ORDER = ["草稿", "待审核", "已认定", "已退出"]
    ACTION_RULES = {"审核认定": "已认定", "退回修改": "草稿", "标记退出": "已退出"}
    NEGATIVE_ACTIONS = []
