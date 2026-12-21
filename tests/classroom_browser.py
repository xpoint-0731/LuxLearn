"""Run separately: python tests/classroom_browser.py (requires Playwright + Edge)."""

import json, os, sys, tempfile, threading, socket
from unittest.mock import patch
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import uvicorn

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
location = Path(tempfile.mkdtemp(prefix="lux-ui-"))
os.environ.update(
    LUX_STORAGE_DIR=str(location),
    LUX_UPLOAD_DIR=str(location / "uploads"),
    DEEPSEEK_KEY="",
)
import demo
from backend.app import app

demo.seed("synthetic-class")
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()
    url = f"http://127.0.0.1:{port}/"
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge")
        p = b.new_page(viewport={"width": 390, "height": 844})
        p.set_default_timeout(5000)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))

        def act(a):
            p.locator(f'[data-lux="{a}"]:visible').first.click()

        p.goto(url + "#market")
        p.wait_for_selector(".market-row")
        p.click("#top-account")
        p.fill("#lg-name", demo.NAMES[0])
        p.fill("#lg-pwd", "synthetic-class")
        p.click("#lg-pane-pwd .primary")
        p.wait_for_selector("#login-mask", state="hidden")
        print("login OK")
        p.locator('[data-note="classroom1"]:visible').first.click()
        p.get_by_text("模拟购买", exact=True).click()
        p.get_by_text("确认支付", exact=True).click()
        row = p.locator("#shelf .lx-row").filter(has_text="导数实战")
        row.locator("[data-lux=read]").click()
        expect(p.locator("#md")).to_contain_text("易错提醒")
        print("purchase to reader OK")
        p.locator("#page-library [data-lux=ask]").click()
        p.fill("#ask-text", "帮我解释这道错题的导数定义")
        p.check("#ask-consent")
        act("send")
        expect(p.locator("#reply")).to_contain_text("未配置")
        expect(p.locator("#reply")).to_contain_text("差商")
        expect(p.locator("#ask-consent")).not_to_be_checked()
        act("close")
        p.wait_for_selector("#lens", state="hidden")
        p.locator("#page-library [data-lux=ask]").click()
        expect(p.locator("#reply")).to_contain_text("差商")
        act("close")
        p.wait_for_selector("#lens", state="hidden")
        print("assistant and reopen OK")
        act("train")
        p.check("#lx-consent")
        act("start")
        expect(p.locator("#page-practice .lx-info")).to_contain_text("未配置")
        expect(p.locator("#page-practice .lx-panel")).to_have_count(5)
        for el in p.locator("#page-practice .lx-panel").all():
            if el.locator(".lx-opt").count():
                el.locator(".lx-opt").first.click()
            else:
                el.locator("input,textarea").fill("99999")
        act("submit")
        p.wait_for_selector(".lx-done")
        act("variant")
        expect(p.locator("#page-practice .lx-panel")).to_have_count(1)
        print("practice to variant OK")
        p.goto(url + "#market")
        p.goto(url + "#practice")
        calls = []

        def synthetic(task, text, *args, **kwargs):
            data = json.loads(text)
            if isinstance(data, dict):
                return {}  # Exercise local fallback with explicit grading consent.
            calls.append(data)
            return {"comments": {x["qid"]: "批改反馈：" + x["user"] for x in data}}

        def start_short():
            p.select_option("#qty", "3")
            for i in [0, 1, 2, 4]:
                p.uncheck(f"#kind{i}")
            expect(p.locator("#lx-consent")).not_to_be_checked()
            p.check("#lx-consent")
            act("start")
            expect(p.locator("#grade-consent")).to_be_checked()
            for i in range(3):
                p.fill("#q" + str(i), "合成答案" + str(i))

        with patch("backend.practice.ask", side_effect=synthetic):
            start_short()
            expect(p.locator("[data-lux=submit]")).to_contain_text("DeepSeek")
            act("submit")
            expect(p.locator(".lx-comment")).to_have_count(3)
            expect(p.locator(".lx-comment").nth(1)).to_contain_text(
                "批改反馈：合成答案1"
            )
            assert len(calls) == 1
            act("train")
            start_short()
            p.uncheck("#grade-consent")
            act("submit")
            expect(p.locator(".lx-grade")).to_contain_text("未授权")
            assert len(calls) == 1
            p.once("dialog", lambda dialog: dialog.accept())
            act("supplement")
            expect(p.locator(".lx-comment")).to_have_count(3)
            assert len(calls) == 2
            act("train")
            start_short()
            p.uncheck("#grade-consent")
            act("submit")
            p.locator("[data-lux=tab][data-key=short]").click()
            recent = p.locator("#studio details.lx-panel").first
            recent.locator("summary").first.click()
            p.once("dialog", lambda dialog: dialog.accept())
            act("supplement")
            expect(recent.locator(".lx-comment")).to_contain_text("合成答案2")
            assert len(calls) == 3 and len(calls[-1]) == 1
            print("one consent, revoke, batch and history grading OK")
        p.goto(url + "#library")
        act("import")
        p.set_input_files("#lx-pdf", root / "examples" / "导数与连续性.pdf")
        act("upload")
        p.wait_for_selector(".lx-page img")
        p.locator("#lx-links [data-lux=locate]").filter(
            has_text="绝对值函数"
        ).first.evaluate("(b)=>b.click()")
        expect(p.locator("#lx-src small")).to_contain_text("第 2 页")
        p.wait_for_selector(".lx-page i")
        print("PDF page 2 OK")
        p.goto(url + "#settings")
        p.select_option("#theme-pick", "dark")
        expect(p.locator(".wordmark img")).to_have_attribute(
            "src", "/assets/assets/luxlearn-logo-dark.svg"
        )
        p.uncheck("#juice")
        expect(p.locator("html")).to_have_attribute("data-juice", "off")
        p.check("#juice")
        p.emulate_media(reduced_motion="reduce")
        expect(p.locator("html")).to_have_attribute("data-juice", "off")
        assert not errors, errors
        print("theme and motion OK")
        b.close()
    server.should_exit = True
    thread.join(timeout=5)
