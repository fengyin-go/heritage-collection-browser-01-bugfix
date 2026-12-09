"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None
    # 本次动作触发的跨模块联动结果（如归档核对写入采集台的明细）
    cross_flows: list[dict[str, Any]] = Field(default_factory=list)


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None
    # ── 技艺建档归档核对：按稳定编号显式选择本次写入的采集单 ──
    archive_no: str | None = None
    collection_id: int | None = None
    collection_no: str | None = None
    collection_ids: list[int] = Field(default_factory=list)
    collection_codes: list[str] = Field(default_factory=list)
    # archive=首次归档 / continue=同一原建档号继续补关联 / photo_first=照片先行
    mode: str | None = None
    # 客户端幂等键（可选）；关联唯一键仍以 建档×采集 为准
    request_key: str | None = None
