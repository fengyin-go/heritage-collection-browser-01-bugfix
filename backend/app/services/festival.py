"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class FestivalService(BaseModuleService):
    MODULE = "festival"
    ENTITY = "节庆记录"
    OPERATION_TERM = "审核记录"
    LIST_FIELDS = ["节庆名称", "举办地区", "举办时段", "参与人数", "主要活动", "组织单位", "记录形式", "备注说明"]
    REQUIRED_FIELDS = ["节庆名称", "举办地区", "举办时段"]
    STATUS_ORDER = ["草稿", "待审核", "已记录", "已发布"]
    ACTION_RULES = {"审核记录": "已记录", "补充资料": "草稿", "公开发布": "已发布"}
    NEGATIVE_ACTIONS = []
