"""技艺建档 ↔ 数字化采集 的显式编号关联与归档核对编排。

修复“关联串单”：
- 旧实现按技艺名称/采集对象做子串模糊匹配，同前缀（其中一条仅末尾多“续页”）
  的采集单会被同一笔归档同时改写存储位置。
- 新实现只认稳定业务编号：建档编号（AR-xx，原建档号）与采集编号（G-xx，采集原编号），
  每笔归档请求必须显式选择本次对应的那一条采集单。
- 关联表以 (archive_id, collection_id) 为唯一键，同一原建档号重试只记一次。
- 录音等资料未完成实际内容核对（资料核对 != 已核准）时，不能写入“已归档至档案库”
  位置；可先归档已核准照片，也可让原档保持待补、等齐后按同一 AR 编号继续。
"""
from __future__ import annotations

import datetime
import re
import threading
from typing import Any

from app.store import store

VERIFIED = "已核准"
PENDING = "待整理"

# 写入数字化采集工作台“存储位置”的统一前缀，便于列表与归档列表对账。
ARCHIVED_PREFIX = "已归档至档案库"

_CODE_SPLIT = re.compile(r"[,，、;；\s]+")


def now_iso() -> str:
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def code_of(row: dict[str, Any], field: str, prefix: str) -> str:
    """取业务编号；老数据没有编号时用 前缀+数字主键 兜底，保证每一行都有稳定编号。"""
    value = str(row.get(field) or "").strip()
    if value:
        return value
    return f"{prefix}-{row.get('id', 0)}"


def archive_no_of(archive: dict[str, Any]) -> str:
    return code_of(archive, "建档编号", "AR")


def collection_no_of(collection: dict[str, Any]) -> str:
    return code_of(collection, "采集编号", "G")


def verify_state_of(collection: dict[str, Any]) -> str:
    return str(collection.get("资料核对") or PENDING).strip() or PENDING


def material_area(collection: dict[str, Any]) -> str:
    kind = str(collection.get("数据类型") or "")
    if any(token in kind for token in ("照片", "图片", "图像", "相片")):
        return "照片档案区"
    if any(token in kind for token in ("录音", "音频", "声音", "音乐")):
        return "录音档案区"
    if "视频" in kind or "影片" in kind:
        return "视频档案区"
    return "综合档案区"


class ArchiveLinkRegistry:
    """归档关联登记表（进程内）。线程安全，支撑两个入口并发办理。"""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._links: list[dict[str, Any]] = []
        self._seq = 0

    @property
    def lock(self) -> threading.RLock:
        return self._lock

    def list_links(
        self,
        archive_no: str | None = None,
        collection_no: str | None = None,
    ) -> list[dict[str, Any]]:
        with self._lock:
            links = [dict(link) for link in self._links]
        if archive_no is not None:
            links = [link for link in links if link["archive_no"] == archive_no]
        if collection_no is not None:
            links = [link for link in links if link["collection_no"] == collection_no]
        return links

    def find_link(self, archive_id: int, collection_id: int) -> dict[str, Any] | None:
        with self._lock:
            for link in self._links:
                if link["archive_id"] == int(archive_id) and link["collection_id"] == int(collection_id):
                    return dict(link)
        return None

    def upsert(
        self,
        *,
        archive: dict[str, Any],
        collection: dict[str, Any],
        phase: str,
        request_key: str | None,
    ) -> tuple[dict[str, Any], bool]:
        """登记一条 建档×采集 关联；同一对对象只创建一次，重试返回已有记录。"""
        with self._lock:
            existing = self.find_link(int(archive["id"]), int(collection["id"]))
            if existing is not None:
                return existing, False
            self._seq += 1
            link = {
                "id": self._seq,
                "archive_id": int(archive["id"]),
                "archive_no": archive_no_of(archive),
                "archive_name": str(archive.get("技艺名称") or ""),
                "collection_id": int(collection["id"]),
                "collection_no": collection_no_of(collection),
                "collection_name": str(collection.get("采集对象") or ""),
                "material_type": str(collection.get("数据类型") or ""),
                "verify_state": verify_state_of(collection),
                "phase": phase,
                "request_key": str(request_key or ""),
                "created_at": now_iso(),
                "updated_at": now_iso(),
            }
            self._links.append(link)
            return dict(link), True


archive_link_registry = ArchiveLinkRegistry()


def _wanted_targets(archive: dict[str, Any], payload: dict[str, Any]) -> list[tuple[str, Any]]:
    """从请求载荷 / 档案登记的关联编号 / 已有关联中，收集精确目标（保留顺序去重）。"""
    wanted: list[tuple[str, Any]] = []
    payload = payload or {}

    if payload.get("collection_id") is not None:
        wanted.append(("id", int(payload["collection_id"])))
    for raw_id in payload.get("collection_ids") or []:
        wanted.append(("id", int(raw_id)))
    if payload.get("collection_no"):
        wanted.append(("no", str(payload["collection_no"]).strip()))
    for raw_no in payload.get("collection_codes") or []:
        wanted.append(("no", str(raw_no).strip()))

    if not wanted:
        # 档案上登记的“本档应含采集”编号清单（如 AR-81 → G-7,G-8）。
        planned = str(archive.get("关联采集编号") or "").strip()
        if planned:
            wanted.extend(("no", token) for token in _CODE_SPLIT.split(planned) if token)

    if not wanted:
        # 重试/继续：按原建档号找回已登记关联。
        for link in archive_link_registry.list_links(archive_no=archive_no_of(archive)):
            wanted.append(("id", link["collection_id"]))

    deduped: list[tuple[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for kind, value in wanted:
        key = (kind, str(value))
        if key not in seen:
            seen.add(key)
            deduped.append((kind, value))
    return deduped


def resolve_targets(
    archive: dict[str, Any], payload: dict[str, Any]
) -> tuple[list[dict[str, Any]], str | None]:
    """把选择解析成数字化采集行；任何无法按编号精确命中的情况都返回错误，绝不模糊匹配。"""
    digit_rows = store.rows("digitization")
    by_id: dict[int, dict[str, Any]] = {int(row.get("id", 0)): row for row in digit_rows}
    by_no: dict[str, dict[str, Any]] = {
        collection_no_of(row): row for row in digit_rows
    }

    targets: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for kind, value in _wanted_targets(archive, payload):
        row = by_id.get(value) if kind == "id" else by_no.get(str(value))
        if row is None:
            label = value
            return [], f"所选数字化采集单不存在：{label}（请按采集编号 G-xx 精确选择）"
        row_id = int(row["id"])
        if row_id in seen_ids:
            continue
        seen_ids.add(row_id)
        targets.append(row)

    if not targets:
        return [], (
            "归档核对缺少所选采集单：请在归档核对中选择本次归档对应的数字化采集（采集编号），"
            "系统不再按名称自动关联，以避免同前缀单据串单。"
        )
    return targets, None


def verification_gate(targets: list[dict[str, Any]]) -> str | None:
    """内容核对闸门：未完成实际内容核对的资料不得正式入档。"""
    for collection in targets:
        if verify_state_of(collection) != VERIFIED:
            return (
                f"采集 {collection_no_of(collection)}《{collection.get('采集对象', '')}》"
                f"资料核对状态为「{verify_state_of(collection)}」，尚未完成实际内容核对，"
                "不能写入已归档位置。可先归档已核准的采集，或等该采集核对完成后按同一建档号继续。"
            )
    return None


def ownership_conflict(archive: dict[str, Any], targets: list[dict[str, Any]]) -> str | None:
    """一张采集单只能挂到一个原建档号；改挂到别的 AR 编号视为串单并拒绝。"""
    archive_no = archive_no_of(archive)
    for collection in targets:
        owner = str(collection.get("原建档编号") or "").strip()
        if owner and owner != archive_no:
            return (
                f"采集 {collection_no_of(collection)} 已归档关联原建档号 {owner}，"
                f"不能改挂到 {archive_no}；如确需调整请先在归档关联中核对处理。"
            )
    return None


def _refresh_archive_scope(archive: dict[str, Any]) -> None:
    """根据关联登记表回写建档记录的归档范围与档案完整度。"""
    archive_no = archive_no_of(archive)
    links = archive_link_registry.list_links(archive_no=archive_no)
    if links:
        archive["归档范围"] = "、".join(
            f"{link['collection_no']}（{link['material_type'] or '资料'}）" for link in links
        )
    planned = [
        token
        for token in _CODE_SPLIT.split(str(archive.get("关联采集编号") or "").strip())
        if token
    ]
    linked_codes = {link["collection_no"] for link in links}
    if planned:
        missing = [code for code in planned if code not in linked_codes]
        if not missing and links:
            archive["档案状态"] = "完整（资料齐套已归档）"
        elif links:
            archive["档案状态"] = f"部分入档（待补：{'、'.join(missing)}）"
        # 尚未登记任何关联时保留原“待补充/采集中”等状态，支持原档待补路径。


def apply_archive_verification(
    archive: dict[str, Any], payload: dict[str, Any] | None = None
) -> dict[str, Any]:
    """执行一笔归档核对：精确更新所选采集的存储位置与原建档编号，并登记唯一关联。"""
    payload = payload or {}
    with archive_link_registry.lock:
        targets, error = resolve_targets(archive, payload)
        if error:
            return {
                "ok": False,
                "message": error,
                "affected_entity": "digitization",
                "affected_ids": [],
            }
        gate = verification_gate(targets)
        if gate:
            return {
                "ok": False,
                "message": gate,
                "affected_entity": "digitization",
                "affected_ids": [],
                "rejected_collection_codes": [
                    collection_no_of(c)
                    for c in targets
                    if verify_state_of(c) != VERIFIED
                ],
            }
        conflict = ownership_conflict(archive, targets)
        if conflict:
            return {
                "ok": False,
                "message": conflict,
                "affected_entity": "digitization",
                "affected_ids": [],
            }

        archive_no = archive_no_of(archive)
        prior_links = archive_link_registry.list_links(archive_no=archive_no)
        phase = str(payload.get("mode") or ("continue" if prior_links else "archive"))
        request_key = payload.get("request_key")

        affected_ids: list[int] = []
        target_codes: list[str] = []
        created_count = 0
        reused_count = 0
        link_snapshots: list[dict[str, Any]] = []

        for collection in targets:
            collection_no = collection_no_of(collection)
            link, created = archive_link_registry.upsert(
                archive=archive,
                collection=collection,
                phase=phase,
                request_key=request_key,
            )
            link_snapshots.append(link)
            if created:
                created_count += 1
            else:
                reused_count += 1

            # ── 写入数字化采集工作台：存储位置 + 原建档编号（与归档列表对账）──
            if not str(collection.get("归档前存储位置") or "").strip():
                collection["归档前存储位置"] = str(collection.get("存储位置") or "")
            collection["原建档编号"] = archive_no
            collection["存储位置"] = (
                f"{ARCHIVED_PREFIX}·原建档号 {archive_no}·"
                f"采集号 {collection_no}·{material_area(collection)}"
            )
            # 已核对资料随归档核对进入已入库状态；只动本笔所选的这一条。
            collection["status"] = "已入库"
            collection["pending"] = False
            collection["abnormal"] = False

            affected_ids.append(int(collection["id"]))
            target_codes.append(collection_no)

        _refresh_archive_scope(archive)

        if created_count:
            message = (
                f"归档核对完成：原建档号 {archive_no} 已精确写入采集台 "
                f"{'、'.join(target_codes)} 的存储位置（新增关联 {created_count} 条"
                f"{f'，幂等复用 {reused_count} 条' if reused_count else ''}；"
                "同前缀其它采集单不受影响）"
            )
        else:
            message = (
                f"重试核对：原建档号 {archive_no} 与采集 {'、'.join(target_codes)} "
                "的原关联只记一次，存储位置与归档列表一致"
            )

        return {
            "ok": True,
            "message": message,
            "affected_entity": "digitization",
            "affected_ids": affected_ids,
            "archive_no": archive_no,
            "collection_codes": target_codes,
            "created_links": created_count,
            "reused_links": reused_count,
            "links": link_snapshots,
        }


def borrowable_materials(only_available: bool = False) -> list[dict[str, Any]]:
    """汇总“真实可借”的已入档资料：关联已登记、采集内容已核准、建档已归档。

    入档优先级决定可借范围：只归档了照片时，这里只出现照片；未核对录音不会出现。
    """
    items: list[dict[str, Any]] = []
    for link in archive_link_registry.list_links():
        archive = store.find("skill_archive", link["archive_id"])
        collection = store.find("digitization", link["collection_id"])
        if archive is None or collection is None:
            continue
        verified = verify_state_of(collection) == VERIFIED
        archived = str(archive.get("status") or "") == "已归档"
        on_loan = str(archive.get("status") or "") == "已借出"
        item = {
            "archive_no": link["archive_no"],
            "archive_name": link["archive_name"],
            "archive_status": archive.get("status", ""),
            "collection_no": link["collection_no"],
            "collection_name": link["collection_name"],
            "material_type": link["material_type"],
            "verify_state": verify_state_of(collection),
            "storage_location": collection.get("存储位置", ""),
            "borrowable": bool(verified and archived and not on_loan),
            "loan_state": "借出中" if on_loan else ("在馆可借" if archived else "未归档"),
        }
        items.append(item)
    if only_available:
        return [item for item in items if item["borrowable"]]
    return items
