"""任务全场景 Chromium E2E 核验脚本（用 /opt/s11-browser 的 Playwright + 系统 Chromium 运行）。

运行：
  /opt/s11-browser/bin/python /workspace/e2e/archive_scenario.py

前置：后端 127.0.0.1:8000 与前端 127.0.0.1:5173 已启动，且后端为最新种子数据。
脚本只依赖 Playwright 与标准库；所有业务断言同时覆盖浏览器页面与后端 API 状态。
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright, Route, Response

BASE_UI = os.environ.get("E2E_UI_BASE", "http://127.0.0.1:5173")
BASE_API = os.environ.get("E2E_API_BASE", "http://127.0.0.1:8000/api")
CHROMIUM = os.environ.get("CHROMIUM_PATH", "/usr/bin/chromium")
SHOT_DIR = Path(os.environ.get("E2E_SHOT_DIR", "/tmp/e2e-shots"))
SHOT_DIR.mkdir(parents=True, exist_ok=True)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    tag = "PASS" if condition else "FAIL"
    print(f"[{tag}] {name}" + (f" — {detail}" if detail and not condition else ""))
    if not condition:
        FAILURES.append(f"{name}: {detail}")


def api_get(path: str):
    with urllib.request.urlopen(f"{BASE_API}{path}", timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def api_post(path: str, payload: dict):
    req = urllib.request.Request(
        f"{BASE_API}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def row_by_code(module: str, code_field: str, code: str) -> dict:
    data = api_get(f"/{module}?size=200")
    for row in data["items"]:
        if str(row.get(code_field)) == code:
            return row
    raise AssertionError(f"缺少 {module} {code}")


async def open_archive_modal(page, archive_row_id: int, expected_code: str) -> None:
    await page.click(f'[data-testid="action-{archive_row_id}-审核归档"]')
    await page.wait_for_selector('[data-testid="archive-modal"]', timeout=8000)
    option = page.locator(
        f'[data-testid="archive-collection-option"][data-code="{expected_code}"]'
    )
    await option.wait_for(state="visible", timeout=5000)
    radio = option.locator('input[type="radio"]')
    if not await radio.is_checked():
        await option.click()
    assert await radio.is_checked(), f"弹窗未选中 {expected_code}"


async def wait_notice(page, fragment: str, timeout: float = 12.0) -> str:
    deadline = time.monotonic() + timeout
    text = ""
    while time.monotonic() < deadline:
        try:
            text = await page.locator('[data-testid="action-notice"]').inner_text(timeout=1000)
        except Exception:
            text = ""
        if fragment in text:
            return text
        await asyncio.sleep(0.15)
    return text


async def wait_links(archive_no: str, count: int, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if api_get(f"/archive-links?archive_no={archive_no}")["total"] >= count:
            return
        await asyncio.sleep(0.25)


async def main() -> int:
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            executable_path=CHROMIUM,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        context = await browser.new_context(viewport={"width": 1600, "height": 1000}, locale="zh-CN")
        context.on("pageerror", lambda exc: print(f"[PAGEERROR] {exc}", file=sys.stderr))

        action_responses: list[Response] = []
        context.on("response", lambda resp: action_responses.append(resp))

        # 统一路由：第一份 AR-71 归档答复延迟 700ms；AR-81 首次答复延迟 1200ms。
        route_state = {
            "a_delayed": False, "b_delayed": False,
            "a_intercept_at": 0.0, "a_fulfill_at": 0.0, "a2_intercept_at": 0.0,
        }

        async def delay_route(route: Route) -> None:
            url = route.request.url
            is_post = route.request.method == "POST"
            try:
                if is_post and "/api/skill_archive/7/actions" in url and not route_state["a_delayed"]:
                    route_state["a_delayed"] = True
                    route_state["a_intercept_at"] = time.monotonic()
                    response = await route.fetch()
                    await asyncio.sleep(0.7)  # 任务要求：第一份归档答复推迟 700ms
                    route_state["a_fulfill_at"] = time.monotonic()
                    await route.fulfill(response=response)
                    return
                if is_post and "/api/skill_archive/8/actions" in url:
                    route_state["a2_intercept_at"] = time.monotonic()
                    await route.continue_()
                    return
                if is_post and "/api/skill_archive/9/actions" in url and not route_state["b_delayed"]:
                    route_state["b_delayed"] = True
                    response = await route.fetch()
                    await asyncio.sleep(1.2)
                    await route.fulfill(response=response)
                    return
            except Exception as exc:  # 页面跳转可能使挂起的答复失效
                print(f"[route] delay handler note: {exc}", file=sys.stderr)
                try:
                    await route.continue_()
                except Exception:
                    pass
                return
            await route.continue_()

        await context.route("**/api/**", delay_route)

        # ── 场景 A：同前缀两条不同采集（一条末尾多“续页”）+ 700ms 延迟并发 ──
        print("\n=== 场景 A：同前缀续页串单修复 + 700ms 延迟并发（双页面入口）===")
        page_a = await context.new_page()  # 办理 AR-71 → G-11（第一份，答复迟到 700ms）
        page_b = await context.new_page()  # 另一入口，弹窗提前打开，迟到期间继续办理 AR-72 → G-12
        await page_a.goto(f"{BASE_UI}/skill_archive", wait_until="networkidle")
        await page_b.goto(f"{BASE_UI}/skill_archive", wait_until="networkidle")
        await page_a.wait_for_selector('[data-testid="row-7"]', timeout=10000)
        await page_b.wait_for_selector('[data-testid="row-8"]', timeout=10000)

        g11_before = row_by_code("digitization", "采集编号", "G-11")
        g12_before = row_by_code("digitization", "采集编号", "G-12")
        check("A0 种子 G-11/G-12 初始为未归档盘位",
              "未归档" in g11_before["存储位置"] and "未归档" in g12_before["存储位置"],
              f'{g11_before["存储位置"]} | {g12_before["存储位置"]}')

        # 先在 B 入口打开 AR-72 核对弹窗并确认默认选中 G-12（保持弹窗待确认）
        await open_archive_modal(page_b, 8, "G-12")
        await page_b.screenshot(path=str(SHOT_DIR / "00a-archive-modal-ar72.png"))

        # A 入口打开 AR-71 弹窗并确认 → 第一份请求被路由延迟 700ms
        await open_archive_modal(page_a, 7, "G-11")
        await page_a.screenshot(path=str(SHOT_DIR / "00b-archive-modal-ar71.png"))
        await page_a.click('[data-testid="confirm-archive"]')

        for _ in range(50):
            if route_state["a_delayed"]:
                break
            await asyncio.sleep(0.02)
        check("A1 第一份 AR-71 归档请求已被延迟路由拦截", route_state["a_delayed"])

        # 第一份答复迟到期间，在另一个入口确认 AR-72（其弹窗早已打开）
        await page_b.click('[data-testid="confirm-archive"]')

        await wait_links("AR-71", 1)
        await wait_links("AR-72", 1)

        g11 = row_by_code("digitization", "采集编号", "G-11")
        g12 = row_by_code("digitization", "采集编号", "G-12")
        check("A2 G-11 只被 AR-71 写入（含 AR-71/G-11）",
              g11["原建档编号"] == "AR-71" and "AR-71" in g11["存储位置"] and "G-11" in g11["存储位置"]
              and "AR-72" not in g11["存储位置"] and "G-12" not in g11["存储位置"],
              g11["存储位置"])
        check("A3 续页单 G-12 只被 AR-72 写入（含 AR-72/G-12）",
              g12["原建档编号"] == "AR-72" and "AR-72" in g12["存储位置"] and "G-12" in g12["存储位置"]
              and "AR-71" not in g12["存储位置"] and "G-11" not in g12["存储位置"],
              g12["存储位置"])

        delay_measured = 0.0
        overlap = False

        notice_a = await wait_notice(page_a, "AR-71", timeout=10)
        notice_b = await wait_notice(page_b, "AR-72", timeout=10)
        check("A6 入口 A 迟到答复到达后提示 AR-71→G-11 准确归档", "AR-71" in notice_a and "G-11" in notice_a, notice_a[:160])
        check("A7 入口 B 提示 AR-72→G-12 准确归档", "AR-72" in notice_b and "G-12" in notice_b, notice_b[:160])

        # 两笔答复都已到达后再读取路由计时，避免在读点上 700ms 睡眠尚未结束
        delay_measured = (route_state["a_fulfill_at"] - route_state["a_intercept_at"]) if route_state["a_fulfill_at"] else 0.0
        overlap = (
            route_state["a2_intercept_at"] > 0
            and route_state["a2_intercept_at"] < route_state["a_fulfill_at"]
        )
        check("A4 第一份答复实际推迟约 700ms", 0.65 <= delay_measured <= 1.5, f"measured={delay_measured:.3f}s")
        check("A5 第二笔请求在第一份迟到窗口内发出（真正并发）", overlap,
              f"a2@{route_state['a2_intercept_at']:.3f} fulfill@{route_state['a_fulfill_at']:.3f}")
        await page_a.screenshot(path=str(SHOT_DIR / "01-scenario-a-entry-a.png"), full_page=True)
        await page_b.screenshot(path=str(SHOT_DIR / "01b-scenario-a-entry-b.png"), full_page=True)

        # 网络响应层核对：两笔动作响应各自携带正确的 collection_codes，且只触发一次联动
        await asyncio.sleep(0.3)
        action_bodies: dict[str, dict] = {}
        for resp in action_responses:
            if resp.request.method != "POST" or "/actions" not in resp.url:
                continue
            if "/skill_archive/7/actions" in resp.url or "/skill_archive/8/actions" in resp.url:
                try:
                    body = await resp.json()
                except Exception:
                    continue
                key = "7" if "/skill_archive/7/actions" in resp.url else "8"
                action_bodies[key] = body
        check("A8 网络响应：AR-71 动作结果为 G-11 且新增关联 1 条",
              action_bodies.get("7", {}).get("ok") is True
              and action_bodies["7"]["cross_flows"][0].get("collection_codes") == ["G-11"]
              and action_bodies["7"]["cross_flows"][0].get("created_links") == 1,
              json.dumps(action_bodies.get("7"), ensure_ascii=False)[:220])
        check("A9 网络响应：AR-72 动作结果为 G-12 且新增关联 1 条",
              action_bodies.get("8", {}).get("ok") is True
              and action_bodies["8"]["cross_flows"][0].get("collection_codes") == ["G-12"]
              and action_bodies["8"]["cross_flows"][0].get("created_links") == 1,
              json.dumps(action_bodies.get("8"), ensure_ascii=False)[:220])

        # UI 重试：在入口 A 对 AR-71 再办一次，应提示原关联只记一次
        await open_archive_modal(page_a, 7, "G-11")
        await page_a.click('[data-testid="confirm-archive"]')
        retry_notice = await wait_notice(page_a, "只记一次", timeout=8)
        check("A10 UI 按原建档号重试提示关联幂等只记一次", "只记一次" in retry_notice, retry_notice[:160])
        links71 = api_get("/archive-links?archive_no=AR-71")["items"]
        check("A11 AR-71 关联登记表仍只有 G-11 一条",
              len(links71) == 1 and links71[0]["collection_no"] == "G-11",
              json.dumps([(l["archive_no"], l["collection_no"]) for l in links71], ensure_ascii=False))

        # HTTP 层再模拟“首答复丢失后按原建档号重试”
        retry_resp = api_post("/skill_archive/7/actions",
                              {"action": "审核归档", "collection_no": "G-11", "archive_no": "AR-71"})
        flow = retry_resp.get("cross_flows", [{}])[0]
        check("A12 HTTP 重试 created_links=0、reused_links=1",
              retry_resp["ok"] and flow.get("created_links") == 0 and flow.get("reused_links") == 1,
              json.dumps(flow, ensure_ascii=False)[:200])
        check("A13 并发后 G-12 仍可独立办理（再核对 AR-72 不影响 G-11）",
              api_post("/skill_archive/8/actions",
                       {"action": "审核归档", "collection_no": "G-12"})["ok"] is True)
        g11 = row_by_code("digitization", "采集编号", "G-11")
        check("A14 G-11 归属始终是 AR-71", g11["原建档编号"] == "AR-71", g11["存储位置"])

        # 数字化采集工作台页面可见正确存储位置与原建档编号
        await page_b.goto(f"{BASE_UI}/digitization", wait_until="networkidle")
        await page_b.wait_for_selector('[data-testid="row-6"]', timeout=8000)

        async def cell_text(page, testid: str, cell_index: int) -> str:
            return await page.locator(f'[data-testid="{testid}"] td').nth(cell_index).inner_text()

        g11_loc = await cell_text(page_b, "row-6", 9)
        g11_owner = await cell_text(page_b, "row-6", 10)
        g12_loc = await cell_text(page_b, "row-7", 9)
        g12_owner = await cell_text(page_b, "row-7", 10)
        check("A15 采集工作台 G-11 单元格显示 AR-71/G-11",
              "AR-71" in g11_loc and "G-11" in g11_loc and g11_owner.strip() == "AR-71", g11_loc)
        check("A16 采集工作台 G-12 单元格显示 AR-72/G-12 且不含 AR-71",
              "AR-72" in g12_loc and "G-12" in g12_loc and "AR-71" not in g12_loc
              and g12_owner.strip() == "AR-72", g12_loc)
        await page_b.screenshot(path=str(SHOT_DIR / "02-scenario-a-digitization.png"), full_page=True)

        await page_a.close()
        await page_b.close()

        # ── 场景 B：AR-81 照片 G-7 已核准 / 录音 G-8 待整理 / AR-82→G-9 同前缀其它档 ──
        print("\n=== 场景 B：AR-81 / G-7 / G-8 / AR-82 资料核对冲突 ===")
        page = await context.new_page()
        page.on("pageerror", lambda exc: print(f"[PAGEERROR-B] {exc}", file=sys.stderr))
        g7 = row_by_code("digitization", "采集编号", "G-7")
        g8 = row_by_code("digitization", "采集编号", "G-8")
        g9 = row_by_code("digitization", "采集编号", "G-9")
        ar81 = row_by_code("skill_archive", "建档编号", "AR-81")
        ar82 = row_by_code("skill_archive", "建档编号", "AR-82")
        check("B0 初始：G-7 已核准、G-8 待整理、G-9 已核准；AR-81/AR-82 待审核",
              g7["资料核对"] == "已核准" and g8["资料核对"] == "待整理" and g9["资料核对"] == "已核准"
              and ar81["status"] == "待审核" and ar82["status"] == "待审核",
              f'{g7["资料核对"]}/{g8["资料核对"]}/{g9["资料核对"]} {ar81["status"]}/{ar82["status"]}')

        # 未核对 G-8 直接归档必须被后端拦截（API 闸门）
        blocked = api_post("/skill_archive/9/actions",
                           {"action": "审核归档", "collection_no": "G-8"})
        check("B1 未核对录音 G-8 归档被拒且提示内容核对",
              blocked["ok"] is False and "实际内容核对" in blocked["message"], blocked.get("message", ""))
        g8_after_block = row_by_code("digitization", "采集编号", "G-8")
        check("B2 被拒后 G-8 位置仍是待整理盘、无原建档号",
              g8_after_block["存储位置"] == "录音待整理盘 A-08" and not g8_after_block.get("原建档编号"),
              g8_after_block["存储位置"])
        check("B3 被拒后 AR-81 仍待审核、无关联登记",
              row_by_code("skill_archive", "建档编号", "AR-81")["status"] == "待审核"
              and api_get("/archive-links?archive_no=AR-81")["total"] == 0)

        # 打开技艺建档，对 AR-81 发起只选 G-7 的归档（首次答复延迟 1200ms，原答复暂不返回）
        await page.goto(f"{BASE_UI}/skill_archive", wait_until="networkidle")
        await page.wait_for_selector('[data-testid="row-9"]', timeout=8000)
        await open_archive_modal(page, 9, "G-7")
        await page.screenshot(path=str(SHOT_DIR / "03-archive-modal-ar81-g7.png"))
        await page.click('[data-testid="confirm-archive"]')
        await asyncio.sleep(0.5)  # 服务端已处理，答复仍被路由持有

        # 重开两个入口页面，查真实状态：照片可借 / 录音仍待补 / 三个编号不乱
        await page.goto(f"{BASE_UI}/skill_archive", wait_until="networkidle")
        ar81_reopen = row_by_code("skill_archive", "建档编号", "AR-81")
        check("B4 重开技艺建档：AR-81 已归档且档案状态标注录音待补",
              ar81_reopen["status"] == "已归档" and "G-8" in str(ar81_reopen.get("档案状态", "")),
              f'{ar81_reopen["status"]} / {ar81_reopen.get("档案状态")}')

        await page.goto(f"{BASE_UI}/digitization", wait_until="networkidle")
        await page.wait_for_selector('[data-testid="row-8"]', timeout=8000)
        g7_reopen = row_by_code("digitization", "采集编号", "G-7")
        g8_reopen = row_by_code("digitization", "采集编号", "G-8")
        g9_reopen = row_by_code("digitization", "采集编号", "G-9")
        check("B5 重开采集台：G-7 位置已写入 AR-81/G-7",
              g7_reopen["原建档编号"] == "AR-81" and "AR-81" in g7_reopen["存储位置"],
              g7_reopen["存储位置"])
        check("B6 G-8 仍是待整理盘、未显示已入档",
              g8_reopen["存储位置"] == "录音待整理盘 A-08" and not g8_reopen.get("原建档编号")
              and "已归档" not in g8_reopen["存储位置"], g8_reopen["存储位置"])
        check("B7 AR-82 的 G-9 保持从江盘 C-09，未被 AR-81 串改",
              g9_reopen["存储位置"] == "从江采集盘 C-09" and not g9_reopen.get("原建档编号"),
              g9_reopen["存储位置"])

        borrow = api_get("/archive-links/borrowable")["items"]
        available = {(i["archive_no"], i["collection_no"]) for i in borrow if i["borrowable"]}
        check("B8 真实可借资料只有 AR-81→G-7 照片（G-8/G-9 不在）",
              ("AR-81", "G-7") in available and ("AR-81", "G-8") not in available
              and ("AR-82", "G-9") not in available,
              json.dumps(sorted({(i["archive_no"], i["collection_no"]) for i in borrow}), ensure_ascii=False))

        g7_loc = await cell_text(page, "row-8", 9)
        g7_owner = await cell_text(page, "row-8", 10)
        g8_verify = await cell_text(page, "row-9", 8)
        g8_loc = await cell_text(page, "row-9", 9)
        g9_loc = await cell_text(page, "row-10", 9)
        g9_owner = await cell_text(page, "row-10", 10)
        check("B9 页面三行编号各归各位（G-7=AR-81 / G-8 待整理A-08 / G-9=C-09 无AR号）",
              "AR-81" in g7_loc and g7_owner.strip() == "AR-81"
              and g8_verify.strip() == "待整理" and "A-08" in g8_loc
              and "C-09" in g9_loc and g9_owner.strip() == "",
              f"G7[{g7_loc}|owner={g7_owner}] G8[{g8_verify}|{g8_loc}] G9[{g9_loc}|owner={g9_owner}]")
        await page.screenshot(path=str(SHOT_DIR / "04-scenario-b-digitization-reopen.png"), full_page=True)

        # G-8 确认完成内容核对（数字化采集工作台动作）
        await page.click('[data-testid="action-9-完成内容核对"]')
        try:
            await page.wait_for_selector('[data-testid="action-notice"]', timeout=8000)
        except Exception:
            pass
        for _ in range(40):
            if row_by_code("digitization", "采集编号", "G-8")["资料核对"] == "已核准":
                break
            await asyncio.sleep(0.2)
        check("B10 G-8 完成内容核对后状态变为已核准",
              row_by_code("digitization", "采集编号", "G-8")["资料核对"] == "已核准")
        await page.screenshot(path=str(SHOT_DIR / "05-scenario-b-g8-verified.png"), full_page=True)

        # 按 AR-81 原号继续：重开技艺建档，弹窗应默认选中尚未关联的 G-8
        await page.goto(f"{BASE_UI}/skill_archive", wait_until="networkidle")
        await page.wait_for_selector('[data-testid="row-9"]', timeout=8000)
        await page.click('[data-testid="action-9-审核归档"]')
        await page.wait_for_selector('[data-testid="archive-modal"]', timeout=8000)
        g8_option = page.locator(
            '[data-testid="archive-collection-option"][data-code="G-8"] input[type="radio"]'
        )
        await g8_option.wait_for(state="visible", timeout=5000)
        g8_checked = await g8_option.is_checked()
        check("B11 继续办理时弹窗默认选中已核准且未关联的 G-8", g8_checked, f"checked={g8_checked}")
        if not g8_checked:
            await page.click('[data-testid="archive-collection-option"][data-code="G-8"]')
        await page.screenshot(path=str(SHOT_DIR / "06-archive-modal-ar81-g8-continue.png"))
        await page.click('[data-testid="confirm-archive"]')
        cont_notice = await wait_notice(page, "G-8", timeout=10)
        check("B12 AR-81 原号继续归档 G-8 成功", "AR-81" in cont_notice and "G-8" in cont_notice,
              cont_notice[:160])

        # 最终对账：三个采集原编号 + AR-82 都不乱；G-7 不二次归档
        ar81_links = api_get("/archive-links?archive_no=AR-81")["items"]
        ar82_links = api_get("/archive-links?archive_no=AR-82")["items"]
        check("B13 AR-81 关联恰好 G-7、G-8 两条（G-7 未二次登记）",
              sorted(l["collection_no"] for l in ar81_links) == ["G-7", "G-8"] and len(ar81_links) == 2,
              json.dumps([(l["archive_no"], l["collection_no"]) for l in ar81_links], ensure_ascii=False))
        g7_final = row_by_code("digitization", "采集编号", "G-7")
        g8_final = row_by_code("digitization", "采集编号", "G-8")
        g9_final = row_by_code("digitization", "采集编号", "G-9")
        check("B14 G-7 位置保持首次写入（含 G-7 不含 G-8）",
              g7_final["原建档编号"] == "AR-81" and "G-7" in g7_final["存储位置"]
              and "G-8" not in g7_final["存储位置"], g7_final["存储位置"])
        check("B15 G-8 现已按 AR-81 原号入档（含 AR-81/G-8）",
              g8_final["原建档编号"] == "AR-81" and "AR-81" in g8_final["存储位置"]
              and "G-8" in g8_final["存储位置"], g8_final["存储位置"])
        check("B16 AR-82/G-9 全程未参与 AR-81（仍无原建档号、盘位不变）",
              g9_final["存储位置"] == "从江采集盘 C-09" and not g9_final.get("原建档编号")
              and ar82_links == [], json.dumps(ar82_links, ensure_ascii=False))
        ar81_final = row_by_code("skill_archive", "建档编号", "AR-81")
        check("B17 AR-81 档案状态齐套完整、归档范围含 G-7/G-8",
              "完整" in str(ar81_final.get("档案状态", ""))
              and "G-7" in str(ar81_final.get("归档范围", ""))
              and "G-8" in str(ar81_final.get("归档范围", "")),
              f'{ar81_final.get("档案状态")} | {ar81_final.get("归档范围")}')
        borrow_final = {(i["archive_no"], i["collection_no"]): i for i in
                        api_get("/archive-links/borrowable")["items"]}
        check("B18 齐套后可借资料含 AR-81 的照片 G-7 与录音 G-8，仍不含 AR-82/G-9",
              ("AR-81", "G-7") in borrow_final and ("AR-81", "G-8") in borrow_final
              and ("AR-82", "G-9") not in borrow_final
              and borrow_final[("AR-81", "G-7")]["borrowable"] is True,
              json.dumps(sorted(borrow_final), ensure_ascii=False))
        await page.goto(f"{BASE_UI}/skill_archive", wait_until="networkidle")
        await page.wait_for_selector('[data-testid="archive-link-panel"]', timeout=8000)
        await page.screenshot(path=str(SHOT_DIR / "07-scenario-b-final-link-panel.png"), full_page=True)

        await page.close()
        await context.close()
        await browser.close()

    print(f"\n共 {CHECKS} 项检查，失败 {len(FAILURES)} 项；截图目录：{SHOT_DIR}")
    if FAILURES:
        print("失败项：")
        for item in FAILURES:
            print(" -", item)
        return 1
    print("ALL_E2E_CHECKS_PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
