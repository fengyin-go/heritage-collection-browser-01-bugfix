"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ItemRegistryService(BaseModuleService):
    MODULE = "item_registry"
    ENTITY = "非遗项目"
    OPERATION_TERM = "审核登记"
    LIST_FIELDS = ["项目名称", "所属类别", "保护级别", "申报地区", "传承谱系", "公布年份", "保护单位", "备注说明"]
    REQUIRED_FIELDS = ["项目名称", "所属类别", "保护级别"]
    STATUS_ORDER = ["草稿", "待审核", "已登记", "已注销"]
    ACTION_RULES = {"审核登记": "已登记", "退回补正": "草稿", "注销项目": "已注销"}
    NEGATIVE_ACTIONS = []
