"""数字化采集领域服务：采集单字段、状态和动作来自业务配置。

新增稳定采集原编号（采集编号 G-xx）与资料核对状态（资料核对）：
- 采集编号是技艺建档归档核对时唯一的精确关联键，杜绝同前缀/续页串单；
- 「完成内容核对」把资料标记为已核准，未核准的录音等资料不能被归档写入档案库。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService


class DigitizationService(BaseModuleService):
    MODULE = "digitization"
    ENTITY = "采集单"
    OPERATION_TERM = "审核入库"
    LIST_FIELDS = [
        "采集编号",
        "采集对象",
        "所属项目",
        "数据类型",
        "采集设备",
        "采集人员",
        "采集日期",
        "数据容量",
        "资料核对",
        "存储位置",
        "原建档编号",
        "备注说明",
    ]
    REQUIRED_FIELDS = ["采集对象", "数据类型", "采集设备"]
    STATUS_ORDER = ["草稿", "待审核", "已入库", "损坏已修复"]
    ACTION_RULES = {
        "审核入库": "已入库",
        "完成内容核对": "已入库",
        "标注损坏": "草稿",
        "修复入库": "损坏已修复",
    }
    NEGATIVE_ACTIONS = []

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        entry, missing = super().create_entry(values)
        if entry is not None:
            # 每条采集单都有稳定采集原编号；未显式填写时按主键兜底 G-<id>。
            if not str(entry.get("采集编号") or "").strip():
                entry["采集编号"] = f"G-{entry['id']}"
            entry["所属项目"] = str(entry.get("所属项目") or "")
            entry["资料核对"] = str(entry.get("资料核对") or "待整理")
            entry["存储位置"] = str(entry.get("存储位置") or "")
            entry["原建档编号"] = str(entry.get("原建档编号") or "")
            entry["归档前存储位置"] = str(entry.get("归档前存储位置") or "")
        return entry, missing

    def run_action_detailed(
        self,
        entry_id: int,
        action: str,
        payload: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, str, list[dict[str, Any]], bool]:
        entry, message, cross_results, ok = super().run_action_detailed(
            entry_id, action, payload
        )
        if entry is not None and ok and action in ("完成内容核对", "审核入库"):
            # 审核入库 / 内容核对完成都意味着采集内容已实际核对齐备；
            # 归档闸门只认「已核准」，因此这里同步核对状态。
            entry["资料核对"] = "已核准"
            if action == "完成内容核对":
                note = str(entry.get("备注说明") or "").strip()
                tag = "内容核对已完成（音视频/照片逐项核对）"
                if tag not in note:
                    entry["备注说明"] = f"{note}；{tag}" if note else tag
        return entry, message, cross_results, ok
