"""Run separately: python tests/classroom_browser.py (requires Playwright + Edge)."""

import json, os, sys, tempfile, threading, socket
from unittest.mock import patch
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import uvicorn
import pypdfium2 as pdfium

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
from backend import app as classroom, storage

classroom.OWNER_UID = storage.load_db()["accounts"][classroom._acc_key(demo.NAMES[2])][
    "uid"
]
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
        p.on("pageerror", lambda e: (print("JS", e), errors.append(str(e))))
        p.on(
            "response",
            lambda r: print("HTTP", r.status, r.url) if r.status >= 400 else None,
        )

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
        expect(p.locator(".lx-delivery")).to_contain_text("导数实战")
        act("instant")
        expect(p.locator("#page-practice .lx-question")).to_have_count(3)
        act("tab")
        expect(p.locator("#lx-doc option:checked")).to_contain_text("导数实战")
        p.goto(url + "#library")
        print("delivery -> instant -> selected document OK")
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
                el.locator("input[id^=q],textarea[id^=q]").fill("99999")
        act("submit")
        p.wait_for_selector(".lx-done")
        act("why")
        entry = p.locator("#ask-text")
        expect(entry).to_have_value("")
        expect(entry).to_have_attribute("placeholder", "先给我提示和追问，为什么这样判断？")
        entry.fill("换")
        assert not entry.evaluate("e=>e.matches(':placeholder-shown')")
        entry.fill("")
        assert entry.evaluate("e=>e.matches(':placeholder-shown')")
        with p.expect_request("**/api/v1/assistant") as req:
            act("send")
        data = req.value.post_data_json
        assert data["question"] == entry.get_attribute("placeholder") and "我的回答" in data["selection"]
        expect(p.locator("#reply .reply-engine")).to_be_visible()
        entry.fill("不要再评原题，换个思路")
        with p.expect_request("**/api/v1/assistant") as req:
            act("send")
        assert req.value.post_data_json["question"] == "不要再评原题，换个思路"
        expect(p.locator("#reply .reply-engine")).to_have_count(2)
        act("close")
        p.wait_for_selector("#lens",state="hidden")
        print("placeholder and isolated question OK")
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
            act("supplement")
            p.click(".lx-confirm .primary")
            expect(p.locator(".lx-comment")).to_have_count(3)
            assert len(calls) == 2
            act("train")
            start_short()
            p.uncheck("#grade-consent")
            act("submit")
            p.locator("[data-lux=tab][data-key=short]").click()
            recent = p.locator("#studio details.lx-panel").first
            recent.locator("summary").first.click()
            act("supplement")
            p.click(".lx-confirm .primary")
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
        p.locator("[data-lux=palette][data-key=blue]").click()
        p.reload()
        expect(p.locator("html")).to_have_attribute("data-palette", "blue")
        act("guide")
        expect(p.locator("#lens")).to_contain_text("底部导航")
        act("close")
        p.goto(url + "#library")
        act("import")
        p.fill("#lx-title", "Python 期末速成")
        p.locator("#lens .math-pad summary").click()
        p.locator(".formula-entry:visible").fill("x^2")
        p.wait_for_selector(".formula-preview msup")
        act("insert-formula")
        expect(p.locator("#lx-text")).to_have_value("$x^2$")
        p.fill(
            "#lx-text",
            "定义：字符串乘法表示重复。\n定义：逻辑与短路求值。\n性质：循环中 break 提前退出。",
        )
        act("create")
        act("train")
        expect(p.locator("#lx-kp")).to_contain_text("短路求值")
        for w in [320, 375, 390, 430, 768, 1024, 1440]:
            p.set_viewport_size({"width": w, "height": 844})
            p.wait_for_timeout(100)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (
                "settings width",
                w,
            )
        p.set_viewport_size({"width": 390, "height": 844})
        p.screenshot(path=str(location / "practice.png"))
        print(location)
        act("week")
        act("plan-draft")
        expect(p.locator("#proposal")).to_contain_text("本地计划")
        act("schedule")
        expect(p.locator("#week-list")).to_contain_text("本周复习")
        p.locator("#week-list [data-lux=train]").first.click()
        p.fill("#kp-search", "字符串")
        act("quick")
        p.wait_for_selector(".lx-code")
        assert p.locator("#page-practice .lx-code").first.inner_text().count("\n") >= 2
        p.evaluate(
            """() => {window.print=()=>{window.printNode=document.querySelector('#lux-print').cloneNode(true)}}"""
        )
        p.screenshot(path=str(location / "code.png"))
        act("print")

        def printed(name):
            p.wait_for_function("!!window.printNode")
            p.evaluate(
                "() => {document.body.append(window.printNode);window.printNode=null}"
            )
            data = p.pdf(format="A4", path=str(location / (name + ".pdf")))
            p.evaluate("document.querySelector('#lux-print').remove()")
            doc = pdfium.PdfDocument(data)
            try:
                parts = []
                for page in doc:
                    text = page.get_textpage()
                    parts.append(text.get_text_bounded())
                    text.close()
                    page.close()
                return "".join("".join(parts).split())
            finally:
                doc.close()

        blank = printed("worksheet")
        assert (
            "练习卷" in blank and "依据" not in blank and "答案与解析" not in blank
        ), blank[:80]
        for el in p.locator("#page-practice .lx-panel").all():
            if el.locator(".lx-opt").count():
                el.locator(".lx-opt").first.click()
            else:
                el.locator("textarea").first.fill("字符串重复")
        act("submit")
        p.wait_for_selector(".lx-done")
        act("answers")
        solved = printed("answers")
        assert "答案与解析" in solved and "依据" in solved, solved[:80]
        print("Edge A4 worksheet and answers PDF readback OK")
        act("flag")
        p.fill(".lx-confirm textarea", "两个相同答案")
        p.click(".lx-confirm .primary")
        expect(p.locator("#page-practice")).to_contain_text("已反馈")
        for w in [320, 375, 390, 430, 768, 1024, 1440]:
            p.set_viewport_size({"width": w, "height": 844})
            p.wait_for_timeout(100)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (
                "paper width",
                w,
            )
        assert not errors, errors
        print(
            "palette, guide, formula, plan, code, print DOM, feedback and seven viewport widths OK"
        )
        act("train")
        p.select_option("#lx-doc", "python-demo")
        expect(p.locator("#lx-kp")).to_contain_text("短路求值")
        p.check("#lx-consent")
        p.check("#practice-remember")
        p.select_option("#lx-kp", "ks1")
        expect(p.locator("#lx-consent")).not_to_be_checked()
        p.select_option("#lx-kp", "")
        expect(p.locator("#lx-consent")).to_be_checked()
        p.goto(url + "#market")
        p.locator('[data-note="classroom2"]:visible').first.click()
        p.locator("#detail-box [data-lux=ask]").click()
        expect(p.locator("#lens .lx-context")).to_be_visible()
        act("close")
        p.wait_for_selector("#lens", state="hidden")
        p.goto(url + "#publish")
        p.select_option("#p-medium", "paper")
        p.fill("#p-title", "微观经济学纸质笔记")
        p.fill("#p-price", "7.5")
        p.fill("#p-content", "仅此一本，教学楼自取")
        p.click("#btn-pub")
        p.wait_for_selector("#page-home.on")
        p.click("#mobile-filter-trigger")
        p.locator("#mobile-medium-options label").filter(has_text="纸质").click()
        p.click("#mobile-filter-form [type=submit]")
        expect(p.locator(".market-row")).to_have_count(1)
        learner = b.new_page(viewport={"width": 390, "height": 844})
        learner.set_default_timeout(6000)
        learner.goto(url + "#market")
        learner.click("#top-account")
        learner.fill("#lg-name", demo.NAMES[1])
        learner.fill("#lg-pwd", "synthetic-class")
        learner.click("#auth-submit")
        learner.wait_for_selector("#login-mask", state="hidden")
        learner.locator(".market-row").filter(has_text="纸质笔记").click()
        learner.get_by_text("模拟购买", exact=True).click()
        learner.get_by_text("确认支付", exact=True).click()
        learner.get_by_text("联系卖家", exact=True).click()
        expect(learner.locator("#chat-with")).to_contain_text(demo.NAMES[0])
        learner.close()
        p.reload()
        p.wait_for_selector(".market-row")
        expect(
            p.locator(".market-row").filter(has_text="微观经济学纸质笔记")
        ).to_have_count(0)
        print("consent scope, detail context, paper checkout, contact and unlisting OK")
        assert not errors, errors
        newbie = b.new_page(viewport={"width": 1280, "height": 850})
        newbie.set_default_timeout(6000)
        newbie.goto(url + "#market")
        newbie.click("#top-account")
        newbie.click("#auth-mode")
        newbie.fill("#lg-name", "体验新生")
        newbie.fill("#lg-pwd", "synthetic-class")
        for i, key in enumerate(("book", "dish")):
            newbie.locator("#new-security select").nth(i).select_option(key)
            newbie.locator("#new-security input").nth(i).fill(f"synthetic-{i}")
        newbie.press("#lg-pwd", "Enter")
        expect(newbie.locator("#lens")).to_contain_text("左侧导航")
        newbie.close()
        admin = b.new_page()
        admin.set_default_timeout(6000)
        admin.goto(url + "#market")
        admin.click("#top-account")
        admin.fill("#lg-name", demo.NAMES[2])
        admin.fill("#lg-pwd", "synthetic-class")
        admin.click("#auth-submit")
        admin.wait_for_selector("#login-mask", state="hidden")
        admin.click("#top-account")
        expect(admin.locator("#admin-box")).to_contain_text("两个相同答案")
        admin.get_by_text("作废此题", exact=True).first.click()
        admin.fill(".lx-confirm textarea", "合成题复核完毕")
        admin.click(".lx-confirm .primary")
        expect(admin.locator("#admin-box")).to_contain_text("合成题复核完毕")
        admin.locator("#admin-box summary").filter(has_text="全部在架").click()
        admin.locator("#admin-box [data-review][value=hidden]:visible").first.click()
        admin.fill(".lx-confirm textarea", "测试移除")
        admin.click(".lx-confirm .primary")
        expect(admin.locator("#admin-box")).to_contain_text("测试移除")
        admin.locator("#admin-box summary").filter(has_text="可恢复").click()
        admin.locator("#admin-box [data-review][value=live]:visible").last.click()
        admin.fill(".lx-confirm textarea", "测试恢复")
        admin.click(".lx-confirm .primary")
        expect(admin.locator("#admin-box")).to_contain_text("测试恢复")
        print("first registration guide and administrator review OK")
        b.close()
    server.should_exit = True
    thread.join(timeout=5)
