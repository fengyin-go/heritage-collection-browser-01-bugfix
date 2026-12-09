"""技艺建档 ↔ 数字化采集 关联串单修复的回归测试。

覆盖任务要求：
1. 同前缀（一条仅末尾多“续页”）两张采集单，归档只改显式选中的那一条；
2. 两个入口并发办理，每笔归档只更新本笔所选采集，另一笔保持原状且可独立办理；
3. 首答复丢失后按原建档号重试，原关联只记一次（幂等）；
4. AR-81 / G-7 照片已核准、G-8 录音待整理、AR-82 / G-9 同前缀其它档的完整剧本；
5. 未核对录音不能显示为已入档；G-8 完成后按 AR-81 原号继续，不二次归档 G-7；
6. HTTP 契约：动作只触发一次联动，归档关联与可借资料接口可对账。
"""
from __future__ import annotations

import threading

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import service_for
from app.services.archive_link import (
    archive_link_registry,
    borrowable_materials,
)
from app.store import store


@pytest.fixture()
def client():
    return TestClient(app)


def _make_pair(prefix: str) -> tuple[int, int, int, int]:
    """新建一对同前缀采集（第二条名称仅末尾多“续页”）和两笔建档，返回 id。"""
    digit = service_for("digitization")
    skill = service_for("skill_archive")

    g1, miss = digit.create_entry({
        "采集编号": f"G-{prefix}-A",
        "采集对象": f"{prefix}同前缀技艺采集",
        "所属项目": f"{prefix}项目",
        "数据类型": "高清视频",
        "采集设备": "4K摄影机",
        "资料核对": "已核准",
        "存储位置": f"{prefix}-原盘位A",
    })
    assert g1 is not None and not miss
    g2, miss = digit.create_entry({
        "采集编号": f"G-{prefix}-B",
        "采集对象": f"{prefix}同前缀技艺采集续页",
        "所属项目": f"{prefix}项目",
        "数据类型": "高清视频",
        "采集设备": "4K摄影机",
        "资料核对": "已核准",
        "存储位置": f"{prefix}-原盘位B",
    })
    assert g2 is not None and not miss

    ar1, miss = skill.create_entry({
        "建档编号": f"AR-{prefix}-A",
        "技艺名称": f"{prefix}同前缀技艺采集",
        "所属项目": f"{prefix}项目",
        "记录形式": "视频",
        "关联采集编号": f"G-{prefix}-A",
    })
    assert ar1 is not None and not miss
    ar2, miss = skill.create_entry({
        "建档编号": f"AR-{prefix}-B",
        "技艺名称": f"{prefix}同前缀技艺采集续页",
        "所属项目": f"{prefix}项目",
        "记录形式": "视频",
        "关联采集编号": f"G-{prefix}-B",
    })
    assert ar2 is not None and not miss
    return int(ar1["id"]), int(ar2["id"]), int(g1["id"]), int(g2["id"])


class TestExplicitCodeAssociation:
    def test_archive_only_updates_selected_same_prefix_collection(self):
        """归档 AR-A 并显式选择 G-A 时，续页单 G-B 的位置必须保持原状。"""
        ar1_id, _ar2_id, g1_id, g2_id = _make_pair("T1")
        skill = service_for("skill_archive")
        g2_before = dict(store.find("digitization", g2_id))

        entry, message, results, ok = skill.run_action_detailed(
            ar1_id, "审核归档", {"collection_no": "G-T1-A"}
        )
        assert ok is True and entry is not None
        assert results and results[0]["ok"] is True
        assert results[0]["affected_ids"] == [g1_id]

        g1 = store.find("digitization", g1_id)
        g2 = store.find("digitization", g2_id)
        assert "AR-T1-A" in g1["存储位置"]
        assert "G-T1-A" in g1["存储位置"]
        assert g1["原建档编号"] == "AR-T1-A"
        # 续页串单对象完全不动
        assert g2["存储位置"] == g2_before["存储位置"] == "T1-原盘位B"
        assert g2.get("原建档编号", "") == ""

    def test_archive_by_collection_id_also_precise(self):
        _, ar2_id, _g1_id, g2_id = _make_pair("T2")
        skill = service_for("skill_archive")
        _entry, _msg, results, ok = skill.run_action_detailed(
            ar2_id, "审核归档", {"collection_id": g2_id}
        )
        assert ok is True
        assert results[0]["collection_codes"] == ["G-T2-B"]
        g2 = store.find("digitization", g2_id)
        assert g2["原建档编号"] == "AR-T2-B"
        assert "AR-T2-B" in g2["存储位置"]


class TestConcurrentArchives:
    def test_two_concurrent_archives_each_own_collection(self):
        """两个入口并发办理：每笔只改本笔所选采集，另一笔位置保持原状且可独立办理。"""
        ar1_id, ar2_id, g1_id, g2_id = _make_pair("CC")
        skill = service_for("skill_archive")
        barrier = threading.Barrier(2)
        outcomes: dict[str, tuple] = {}

        def archive(ar_id: int, code: str, key: str) -> None:
            barrier.wait()
            outcomes[key] = skill.run_action_detailed(
                ar_id, "审核归档", {"collection_no": code}
            )

        t1 = threading.Thread(target=archive, args=(ar1_id, "G-CC-A", "A"))
        t2 = threading.Thread(target=archive, args=(ar2_id, "G-CC-B", "B"))
        t1.start(); t2.start(); t1.join(); t2.join()

        assert outcomes["A"][3] is True and outcomes["B"][3] is True
        assert outcomes["A"][2][0]["affected_ids"] == [g1_id]
        assert outcomes["B"][2][0]["affected_ids"] == [g2_id]

        g1, g2 = store.find("digitization", g1_id), store.find("digitization", g2_id)
        assert g1["原建档编号"] == "AR-CC-A" and "AR-CC-A" in g1["存储位置"]
        assert g2["原建档编号"] == "AR-CC-B" and "AR-CC-B" in g2["存储位置"]

        links = archive_link_registry.list_links()
        pair_keys = {(l["archive_no"], l["collection_no"]) for l in links
                     if l["archive_no"].startswith("AR-CC")}
        assert pair_keys == {("AR-CC-A", "G-CC-A"), ("AR-CC-B", "G-CC-B")}

        # 另一笔所选采集在并发后仍可独立办理：对 G-B 再做一次幂等核对不串改 G-A
        entry, _msg, results, ok = skill.run_action_detailed(
            ar2_id, "审核归档", {"collection_no": "G-CC-B"}
        )
        assert ok is True
        assert results[0]["created_links"] == 0  # 原关联已存在，不重复记
        assert store.find("digitization", g1_id)["原建档编号"] == "AR-CC-A"


class TestRetryIdempotency:
    def test_retry_by_archive_number_records_link_once(self):
        """首答复丢失后按同一建档号重试：关联表只有一条，存储位置收敛一致。"""
        ar1_id, _ar2, g1_id, _g2 = _make_pair("RT")
        skill = service_for("skill_archive")
        payload = {"collection_no": "G-RT-A", "archive_no": "AR-RT-A",
                   "request_key": "req-rt-1"}

        first = skill.run_action_detailed(ar1_id, "审核归档", payload)
        assert first[3] is True
        assert first[2][0]["created_links"] == 1

        # 模拟答复丢失后客户端按原建档号重试（同一行、同一动作、同一选择）
        retry = skill.run_action_detailed(ar1_id, "审核归档", payload)
        assert retry[3] is True
        assert retry[2][0]["created_links"] == 0
        assert retry[2][0]["reused_links"] == 1

        links = archive_link_registry.list_links(archive_no="AR-RT-A")
        assert len(links) == 1
        assert links[0]["collection_no"] == "G-RT-A"

        g1 = store.find("digitization", g1_id)
        assert g1["原建档编号"] == "AR-RT-A"
        assert "AR-RT-A" in g1["存储位置"]

        # 直接重复执行编排函数同样幂等
        again = service_for("skill_archive").run_action(ar1_id, "审核归档", payload)
        assert again[0] is not None
        assert len(archive_link_registry.list_links(archive_no="AR-RT-A")) == 1


class TestAR81MaterialsConflictScenario:
    """完整剧本：AR-81 + G-7 照片已核准 / G-8 录音待整理 / AR-82 + G-9 同前缀其它档。"""

    def test_full_journey_photo_first_then_recording_continue(self):
        skill = service_for("skill_archive")
        digit = service_for("digitization")

        ar81 = next(r for r in store.rows("skill_archive") if r.get("建档编号") == "AR-81")
        ar82 = next(r for r in store.rows("skill_archive") if r.get("建档编号") == "AR-82")
        g7 = next(r for r in store.rows("digitization") if r.get("采集编号") == "G-7")
        g8 = next(r for r in store.rows("digitization") if r.get("采集编号") == "G-8")
        g9 = next(r for r in store.rows("digitization") if r.get("采集编号") == "G-9")
        ar81_id, ar82_id = int(ar81["id"]), int(ar82["id"])
        g7_id, g8_id, g9_id = int(g7["id"]), int(g8["id"]), int(g9["id"])

        # 初始状态核对
        assert g7["资料核对"] == "已核准"
        assert g8["资料核对"] == "待整理"
        assert g9["资料核对"] == "已核准"
        assert ar81["status"] == "待审核"
        assert g8["存储位置"] == "录音待整理盘 A-08"
        g9_before = dict(g9)
        ar82_before = dict(ar82)

        # 1) G-8 未核对时直接归档 AR-81→G-8 必须被拦截，状态与位置不变、无关联
        blocked = skill.run_action_detailed(
            ar81_id, "审核归档", {"collection_no": "G-8"}
        )
        assert blocked[3] is False
        assert "实际内容核对" in blocked[1]
        assert store.find("skill_archive", ar81_id)["status"] == "待审核"
        assert store.find("digitization", g8_id)["存储位置"] == "录音待整理盘 A-08"
        assert archive_link_registry.list_links(archive_no="AR-81") == []

        # 2) 发起 AR-81 归档并只选已核准照片 G-7（首答复可延迟/丢失的服务端效果）
        first = skill.run_action_detailed(
            ar81_id, "审核归档", {"collection_no": "G-7", "mode": "photo_first"}
        )
        assert first[3] is True and first[2][0]["ok"] is True
        assert first[2][0]["affected_ids"] == [g7_id]

        ar81_after = store.find("skill_archive", ar81_id)
        g7_after = store.find("digitization", g7_id)
        g8_after = store.find("digitization", g8_id)
        g9_after = store.find("digitization", g9_id)
        assert ar81_after["status"] == "已归档"
        assert g7_after["原建档编号"] == "AR-81"
        assert "AR-81" in g7_after["存储位置"] and "G-7" in g7_after["存储位置"]
        # 待整理录音仍在原盘位，绝不显示已入档
        assert g8_after["存储位置"] == "录音待整理盘 A-08"
        assert g8_after.get("原建档编号", "") == ""
        assert "已归档" not in g8_after["存储位置"]
        # 同前缀其它档 AR-82 / G-9 完全不参与
        assert g9_after["存储位置"] == g9_before["存储位置"] == "从江采集盘 C-09"
        assert g9_after.get("原建档编号", "") == ""
        assert store.find("skill_archive", ar82_id)["status"] == ar82_before["status"] == "待审核"

        # 3) 真实可借资料：只有 G-7 照片
        borrowable = borrowable_materials(only_available=True)
        codes = {(i["archive_no"], i["collection_no"]) for i in borrowable}
        assert ("AR-81", "G-7") in codes
        assert ("AR-81", "G-8") not in codes
        assert ("AR-82", "G-9") not in codes

        # 4) 首答复丢失后按 AR-81 原号重试 G-7：G-7 关联仍只记一次
        retry = skill.run_action_detailed(
            ar81_id, "审核归档", {"collection_no": "G-7", "mode": "photo_first"}
        )
        assert retry[3] is True
        assert retry[2][0]["created_links"] == 0
        ar81_links = archive_link_registry.list_links(archive_no="AR-81")
        assert [l["collection_no"] for l in ar81_links] == ["G-7"]

        # 5) G-8 完成实际内容核对（数字化采集工作台动作）
        verify_entry, verify_msg, _r, verify_ok = digit.run_action_detailed(
            g8_id, "完成内容核对", {}
        )
        assert verify_ok and verify_entry is not None
        assert store.find("digitization", g8_id)["资料核对"] == "已核准"

        # 6) 按 AR-81 原号继续，选择 G-8；不再二次归档 G-7
        cont = skill.run_action_detailed(
            ar81_id, "审核归档", {"collection_no": "G-8", "mode": "continue"}
        )
        assert cont[3] is True and cont[2][0]["ok"] is True
        assert cont[2][0]["affected_ids"] == [g8_id]
        assert cont[2][0]["created_links"] == 1

        links = archive_link_registry.list_links(archive_no="AR-81")
        assert sorted(l["collection_no"] for l in links) == ["G-7", "G-8"]
        assert len(links) == 2  # G-7 没有被二次登记

        g7_final = store.find("digitization", g7_id)
        g8_final = store.find("digitization", g8_id)
        assert g7_final["原建档编号"] == "AR-81"
        assert g8_final["原建档编号"] == "AR-81"
        assert "AR-81" in g8_final["存储位置"] and "G-8" in g8_final["存储位置"]
        # G-7 的位置仍是首次写入的那条（未被 G-8 办理覆盖成别的采集号）
        assert "G-7" in g7_final["存储位置"] and "G-8" not in g7_final["存储位置"]
        assert store.find("skill_archive", ar81_id)["档案状态"].startswith("完整")

        # 7) 齐套后可借照片与录音；AR-82/G-9 始终不在 AR-81 可借范围
        borrowable = borrowable_materials(only_available=True)
        code_map = {(i["archive_no"], i["collection_no"]): i for i in borrowable}
        assert ("AR-81", "G-7") in code_map and ("AR-81", "G-8") in code_map
        assert ("AR-82", "G-9") not in code_map
        assert code_map[("AR-81", "G-7")]["material_type"] == "高清照片"

        # 8) AR-82 仍可独立办理自己的 G-9，不影响 AR-81
        ar82_result = skill.run_action_detailed(
            ar82_id, "审核归档", {"collection_no": "G-9"}
        )
        assert ar82_result[3] is True
        g9_final = store.find("digitization", g9_id)
        assert g9_final["原建档编号"] == "AR-82"
        assert "AR-82" in g9_final["存储位置"]
        assert store.find("digitization", g7_id)["原建档编号"] == "AR-81"
        assert store.find("digitization", g8_id)["原建档编号"] == "AR-81"


class TestWaitForAllMaterialsPath:
    """允许原档保持待补、等齐录音后再整体归档（用独立数据验证该策略不被强制先行）。"""

    def test_archive_remains_pending_until_recording_ready(self):
        ar_id, _ar2, g_photo_id, g_audio_id = _make_pair("WAIT")
        # 把第二张采集改成待整理录音，模拟同档照片+录音
        audio = store.find("digitization", g_audio_id)
        audio["数据类型"] = "采访录音 WAV"
        audio["资料核对"] = "待整理"
        audio["存储位置"] = "录音待整理盘 W-8"
        skill = service_for("skill_archive")
        digit = service_for("digitization")

        ar = store.find("skill_archive", ar_id)
        # 尝试整体归档（载荷给出两张）→ 因录音未核对被拦截，原档状态不变（新登记为草稿）
        blocked = skill.run_action_detailed(
            ar_id, "审核归档",
            {"collection_codes": ["G-WAIT-A", "G-WAIT-B"]},
        )
        assert blocked[3] is False
        assert store.find("skill_archive", ar_id)["status"] == "草稿"
        assert archive_link_registry.list_links(archive_no=ar["建档编号"]) == []

        # 录音核对完成后整体归档两张
        digit.run_action_detailed(g_audio_id, "完成内容核对", {})
        done = skill.run_action_detailed(
            ar_id, "审核归档",
            {"collection_codes": ["G-WAIT-A", "G-WAIT-B"], "mode": "whole"},
        )
        assert done[3] is True
        assert sorted(done[2][0]["collection_codes"]) == ["G-WAIT-A", "G-WAIT-B"]
        links = archive_link_registry.list_links(archive_no=ar["建档编号"])
        assert len(links) == 2


class TestHttpContract:
    def test_action_endpoint_triggers_link_once_and_exposes_links(self, client):
        ar1_id, _ar2, g1_id, _g2 = _make_pair("HTTP")
        resp = client.post(
            f"/api/skill_archive/{ar1_id}/actions",
            json={"action": "审核归档", "collection_no": "G-HTTP-A"},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ok"] is True
        assert len(body["cross_flows"]) == 1  # 服务层只触发一次，路由不再重复钩子
        flow = body["cross_flows"][0]
        assert flow["ok"] is True
        assert flow["created_links"] == 1
        assert flow["affected_ids"] == [g1_id]

        links_resp = client.get("/api/archive-links", params={"archive_no": "AR-HTTP-A"})
        assert links_resp.status_code == 200
        links = links_resp.json()["items"]
        assert len(links) == 1 and links[0]["collection_no"] == "G-HTTP-A"

        borrow = client.get("/api/archive-links/borrowable", params={"only_available": "true"})
        assert borrow.status_code == 200
        pairs = {(i["archive_no"], i["collection_no"]) for i in borrow.json()["items"]}
        assert ("AR-HTTP-A", "G-HTTP-A") in pairs

    def test_http_retry_is_idempotent(self, client):
        ar1_id, _ar2, _g1, _g2 = _make_pair("RETRY")
        url = f"/api/skill_archive/{ar1_id}/actions"
        payload = {"action": "审核归档", "collection_no": "G-RETRY-A"}
        first = client.post(url, json=payload).json()
        second = client.post(url, json=payload).json()
        assert first["ok"] and second["ok"]
        assert first["cross_flows"][0]["created_links"] == 1
        assert second["cross_flows"][0]["created_links"] == 0
        links = client.get("/api/archive-links", params={"archive_no": "AR-RETRY-A"}).json()["items"]
        assert len(links) == 1

    def test_http_unverified_recording_rejected(self, client):
        # 直接构造一条新的待整理录音与建档，验证 HTTP 层闸门与错误契约
        digit = service_for("digitization")
        audio, miss = digit.create_entry({
            "采集编号": "G-HTTP-PEND",
            "采集对象": "HTTP 待整理录音",
            "数据类型": "采访录音 WAV",
            "采集设备": "录音机",
            "资料核对": "待整理",
            "存储位置": "待整理盘",
        })
        assert audio is not None and not miss
        ar, miss = service_for("skill_archive").create_entry({
            "建档编号": "AR-HTTP-PEND",
            "技艺名称": "HTTP 录音待补档",
            "所属项目": "HTTP 项目",
            "记录形式": "录音",
        })
        assert ar is not None and not miss

        resp = client.post(
            f"/api/skill_archive/{ar['id']}/actions",
            json={"action": "审核归档", "collection_no": "G-HTTP-PEND"},
        )
        body = resp.json()
        assert body["ok"] is False
        assert "实际内容核对" in body["message"]
        assert store.find("digitization", audio["id"])["存储位置"] == "待整理盘"
        assert archive_link_registry.list_links(archive_no="AR-HTTP-PEND") == []
