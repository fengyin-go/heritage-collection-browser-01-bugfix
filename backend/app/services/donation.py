"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DonationService(BaseModuleService):
    MODULE = "donation"
    ENTITY = "捐赠记录"
    OPERATION_TERM = "审核接收"
    LIST_FIELDS = ["捐赠方", "捐赠内容", "评估价值", "接收日期", "接收单位", "使用方向", "公示状态", "备注说明"]
    REQUIRED_FIELDS = ["捐赠方", "捐赠内容", "评估价值"]
    STATUS_ORDER = ["草稿", "待审核", "已接收", "已公示"]
    ACTION_RULES = {"审核接收": "已接收", "退回核实": "草稿", "公示记录": "已公示"}
    NEGATIVE_ACTIONS = []
