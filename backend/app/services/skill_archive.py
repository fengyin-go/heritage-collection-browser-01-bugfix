"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

技艺建档与数字化采集的关联串单修复集中在 archive_link 编排：
- 归档动作必须携带显式选择的采集编号（collection_no/collection_id）；
- 未完成内容核对的资料在状态流转前被拦截，不会被写成已入档；
- 首答复丢失后的重试（状态已是已归档、基类不再触发钩子）在此按原建档号幂等补写。
"""
from __future__ import annotations

from typing import Any

from app.services.archive_link import (
    apply_archive_verification,
    ownership_conflict,
    resolve_targets,
    verification_gate,
)
from app.services.base import BaseModuleService
from app.store import store


class SkillArchiveService(BaseModuleService):
    MODULE = "skill_archive"
    ENTITY = "建档记录"
    OPERATION_TERM = "审核归档"
    LIST_FIELDS = [
        "建档编号",
        "技艺名称",
        "所属项目",
        "记录形式",
        "采集人员",
        "采集日期",
        "存储介质",
        "档案状态",
        "关联采集编号",
        "归档范围",
        "备注说明",
    ]
    REQUIRED_FIELDS = ["技艺名称", "所属项目", "记录形式"]
    STATUS_ORDER = ["草稿", "待审核", "已归档", "已借出"]
    ACTION_RULES = {"审核归档": "已归档", "退回重采": "草稿", "办理借阅": "已借出"}
    NEGATIVE_ACTIONS = []

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        entry, missing = super().create_entry(values)
        if entry is not None:
            # 每个建档记录都有稳定原建档号；未显式填写时按主键兜底 AR-<id>。
            if not str(entry.get("建档编号") or "").strip():
                entry["建档编号"] = f"AR-{entry['id']}"
            entry["关联采集编号"] = str(entry.get("关联采集编号") or "")
            entry["归档范围"] = str(entry.get("归档范围") or "")
        return entry, missing

    def run_action_detailed(
        self,
        entry_id: int,
        action: str,
        payload: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, str, list[dict[str, Any]], bool]:
        payload = payload or {}

        # 归档核对前置闸门：在主状态流转之前完成“选单精确性 + 资料核对 + 归属冲突”校验，
        # 校验不通过时建档记录保持原状态，未核对录音绝不会被写成已入档。
        if action == "审核归档":
            entry = store.find(self.MODULE, entry_id)
            if entry is not None:
                targets, error = resolve_targets(entry, payload)
                if error:
                    return entry, error, [{"ok": False, "message": error}], False
                gate_message = verification_gate(targets)
                if gate_message:
                    return entry, gate_message, [{"ok": False, "message": gate_message}], False
                conflict_message = ownership_conflict(entry, targets)
                if conflict_message:
                    return entry, conflict_message, [{"ok": False, "message": conflict_message}], False

        entry, message, cross_results, ok = super().run_action_detailed(
            entry_id, action, payload
        )

        # 重试收敛：首次请求已在服务端完成（状态已为目标态，基类因 old==target 跳过钩子），
        # 客户端按原建档号重试时，这里幂等补做一次核对——关联登记表保证只记一次。
        if (
            action == "审核归档"
            and entry is not None
            and ok
            and not cross_results
        ):
            cross_results = [apply_archive_verification(entry, payload)]

        return entry, message, cross_results, ok
