"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class WorkshopService(BaseModuleService):
    MODULE = "workshop"
    ENTITY = "基地"
    OPERATION_TERM = "审核基地"
    LIST_FIELDS = ["基地名称", "依托单位", "传习项目", "场地面积", "设施配备", "挂牌日期", "运行状态", "备注说明"]
    REQUIRED_FIELDS = ["基地名称", "依托单位", "传习项目"]
    STATUS_ORDER = ["草稿", "待审核", "已挂牌", "已撤销"]
    ACTION_RULES = {"审核基地": "已挂牌", "挂牌运行": "草稿", "撤销基地": "已撤销"}
    NEGATIVE_ACTIONS = ["撤销基地"]
