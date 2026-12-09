"""归档关联核对接口：供技艺建档/数字化采集两个工作台对账与借阅查询。

- GET /api/archive-links            归档↔采集 的显式编号关联登记表
- GET /api/archive-links/borrowable 真实可借的已核准入档资料（未核对录音不出现）
"""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.services.archive_link import (
    archive_link_registry,
    borrowable_materials,
)

router = APIRouter(prefix="/api/archive-links", tags=["归档关联核对"])


@router.get("")
def list_archive_links(
    archive_no: str | None = Query(default=None),
    collection_no: str | None = Query(default=None),
) -> dict[str, object]:
    """列出归档关联；可按原建档号或采集原编号过滤。"""
    links = archive_link_registry.list_links(
        archive_no=archive_no or None,
        collection_no=collection_no or None,
    )
    return {"items": links, "total": len(links)}


@router.get("/borrowable")
def list_borrowable_materials(
    only_available: bool = Query(default=False, description="只返回当前在馆可借"),
) -> dict[str, object]:
    """返回经归档核对、内容已核准的可借资料；待整理录音不会出现在结果中。"""
    items = borrowable_materials(only_available=only_available)
    return {"items": items, "total": len(items)}
