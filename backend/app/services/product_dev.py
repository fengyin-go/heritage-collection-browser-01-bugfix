"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ProductDevService(BaseModuleService):
    MODULE = "product_dev"
    ENTITY = "文创产品"
    OPERATION_TERM = "审核登记"
    LIST_FIELDS = ["产品名称", "设计来源", "开发单位", "投产日期", "销售渠道", "销售数量", "版权状态", "备注说明"]
    REQUIRED_FIELDS = ["产品名称", "设计来源", "开发单位"]
    STATUS_ORDER = ["草稿", "待审核", "已投产", "已停产"]
    ACTION_RULES = {"审核登记": "已投产", "退回修改": "草稿", "标记停产": "已停产"}
    NEGATIVE_ACTIONS = []
