"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class MediaCoverageService(BaseModuleService):
    MODULE = "media_coverage"
    ENTITY = "报道记录"
    OPERATION_TERM = "审核收录"
    LIST_FIELDS = ["报道主题", "媒体名称", "报道类型", "发布日期", "覆盖范围", "社会反响", "存档链接", "备注说明"]
    REQUIRED_FIELDS = ["报道主题", "媒体名称", "报道类型"]
    STATUS_ORDER = ["草稿", "待审核", "已收录", "已下线"]
    ACTION_RULES = {"审核收录": "已收录", "修正信息": "草稿", "下线处理": "已下线"}
    NEGATIVE_ACTIONS = ["下线处理"]
