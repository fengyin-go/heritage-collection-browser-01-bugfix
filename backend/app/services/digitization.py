"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DigitizationService(BaseModuleService):
    MODULE = "digitization"
    ENTITY = "采集单"
    OPERATION_TERM = "审核入库"
    LIST_FIELDS = ["采集对象", "数据类型", "采集设备", "采集人员", "采集日期", "数据容量", "存储位置", "备注说明"]
    REQUIRED_FIELDS = ["采集对象", "数据类型", "采集设备"]
    STATUS_ORDER = ["草稿", "待审核", "已入库", "损坏已修复"]
    ACTION_RULES = {"审核入库": "已入库", "标注损坏": "草稿", "修复入库": "损坏已修复"}
    NEGATIVE_ACTIONS = []
