"""Run separately: python tests/showcase_browser.py (requires Playwright + Edge)."""

import json, os, sys, tempfile, threading, socket

from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import uvicorn
import pypdfium2 as pdfium

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
location = Path(tempfile.mkdtemp(prefix="lux-show-"))
os.environ.update(
    LUX_STORAGE_DIR=str(location),
    LUX_UPLOAD_DIR=str(location / "uploads"),
    DEEPSEEK_KEY="",
)
print(location)
import demo
from backend.app import app

demo.seed("synthetic-class")
from backend import storage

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

        def shot(name):
            p.evaluate("window.scrollTo(0,0)")
            p.wait_for_timeout(360)
            p.screenshot(path=str(location / (name + ".png")), animations="disabled")

        def widths(name):
            for w in [320, 375, 390, 430, 768, 1024, 1440]:
                p.set_viewport_size(dict(width=w, height=844 if w < 800 else 900))
                p.wait_for_timeout(95)
                excess = p.evaluate("document.documentElement.scrollWidth-innerWidth")
                if excess > 1:
                    print(
                        name,
                        w,
                        excess,
                        p.evaluate(
                            """Array.from(document.querySelectorAll('.page.on *')).filter(e=>e.getBoundingClientRect().right>innerWidth+3).slice(0,6).map(e=>e.className)"""
                        ),
                    )
                    raise AssertionError((name, w, excess))
                if name in ("04高数", "09Python", "05交卷"):
                    p.evaluate(
                        'window.scrollTo({top:document.documentElement.scrollHeight,behavior:"instant"})'
                    )
                    assert p.evaluate(
                        """()=>{const b=document.querySelector('#page-practice [data-lux=submit]')||[...document.querySelectorAll('#page-practice .lx-panel')].at(-1);const dock=document.querySelector('.mobile-tabs').getBoundingClientRect();return b.getBoundingClientRect().bottom<=(dock.height?dock.top:innerHeight)+1}"""
                    ), (name, w, "dock")
                if w in [390, 1440]:
                    shot(name + "-" + str(w))
            print(name, "checked")

        p.click("#top-account")
        p.click(".account-gear")
        expect(p.locator(".mobile-tab[aria-current=page]")).to_have_attribute(
            "data-view", "page-me"
        )
        p.go_back()
        p.wait_for_selector(".account-gear")
        p.go_forward()
        widths("设置")

        def lum(rgb):
            linear = [
                v / 3294.6 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4
                for v in rgb
            ]
            return sum(x * y for x, y in zip(linear, [0.2126, 0.7152, 0.0722])) + 0.05

        for mode in ["dark", "light"]:
            p.select_option("#theme-pick", mode)
            for key in ["blue", "slate", "violet", "clay", "forest"]:
                p.click(f"[data-lux=palette][data-key={key}]")
                shot("主题-" + key + "-" + mode)
                colors = p.evaluate(
                    """()=>{const ctx=document.createElement('canvas').getContext('2d');const el=document.createElement('span');document.body.append(el);const result=['ink','sub','card','paper','bg','solid','solid-text'].map(v=>{el.style.color=`var(--${v})`;ctx.fillStyle=getComputedStyle(el).color;ctx.fillRect(0,0,1,1);return Array.from(ctx.getImageData(0,0,1,1).data).slice(0,3)});el.remove();return result}"""
                )
                l = list(map(lum, colors))
                ratios = [
                    max(a, b) / min(a, b)
                    for a, b in [(x, y) for x in l[:2] for y in l[2:5]] + [(l[5], l[6])]
                ]
                print(mode, key, round(min(ratios), 2))
                assert min(ratios) >= 4.5
        p.reload()
        p.wait_for_selector("#theme-pick")
        assert p.url.endswith("#settings")
        p.evaluate("navigator.clipboard.writeText=async text=>{window.copied=text}")
        result = p.evaluate(
            """()=>{let r=document.createElement('div');r.id='fixtures';document.body.append(r);for(let l of ['python','c','cpp','javascript','sql','unknown']){let pre=document.createElement('pre'),c=document.createElement('code');c.dataset.lang=l;c.textContent=l==='sql'?'SELECT 5 FROM t':('print(42)\\n'.repeat(6)+'<b>中文</b>');pre.append(c);r.append(pre)}Reading.decorate(r);return [...r.querySelectorAll('code')].map(e=>!!e.querySelector('.token'))}"""
        )
        assert result == [True] * 5 + [False], result
        p.locator("#fixtures button").first.click()
        assert p.evaluate("window.copied") == "print(42)\n" * 6 + "<b>中文</b>"
        p.evaluate("document.querySelector('#fixtures').remove()")
        seller = b.new_page()
        seller.goto(url + "#market")
        seller.click("#top-account")
        seller.fill("#lg-name", demo.NAMES[1])
        seller.fill("#lg-pwd", "synthetic-class")
        seller.click("#lg-pane-pwd .primary")
        seller.wait_for_selector("#login-mask", state="hidden")
        p.goto(url + "#market")
        p.wait_for_selector(".market-row")
        widths("01市场")
        p.locator('[data-note="classroom1"]:visible').first.click()
        p.get_by_text("模拟购买", exact=True).wait_for()
        widths("02详情")
        p.get_by_text("模拟购买", exact=True).click()
        p.get_by_text("确认支付", exact=True).click()
        p.wait_for_selector(".lx-delivery")
        widths("03交付")
        seller.reload()
        seller.click("#top-account")
        seller.wait_for_selector(".account-gear")
        expect(seller.locator("#page-me")).to_contain_text("导数实战")
        p.evaluate(
            '()=>{window.print=()=>{window.printNode=document.querySelector("#lux-print").cloneNode(true)}}'
        )

        def answer(name=None, wrong=False):
            p.wait_for_selector("[data-lux=submit]:visible")
            with storage.sql() as c:
                qs = json.loads(
                    c.execute(
                        "select questions from papers order by rowid desc limit 1"
                    ).fetchone()[0]
                )
            print(
                name, [(q["kp"], q.get("template"), q["kind"], q["answer"]) for q in qs]
            )
            assert all(q["quote"] and q["source"] for q in qs)
            if name:
                assert (
                    len(set(q["kp"] for q in qs)) == 3
                    and len(set(q["template"] for q in qs)) == 3
                )
                widths(name)
                act("print")
                blank = printed(name + "-空白卷")
                assert (
                    "练习卷" in blank and "依据" not in blank and "解析：" not in blank
                )
            for i, (el, q) in enumerate(
                zip(p.locator("#page-practice .lx-panel").all(), qs)
            ):
                if q["options"]:
                    j = q["options"].index(q["answer"])
                    el.locator(".lx-opt").nth(
                        (j + int(wrong and not i)) % len(q["options"])
                    ).click()
                else:
                    el.locator("input[id^=q],textarea[id^=q]").fill(
                        "99999" if wrong and not i else q["answer"]
                    )
            act("submit")
            p.wait_for_selector(".lx-done")
            if name:
                act("answers")
                solved = printed(name + "-解析卷")
                assert "答案与解析" in solved and "依据" in solved
            return qs[0]

        act("instant")
        orig = answer("04高数", True)
        widths("05交卷")
        act("cite")
        p.wait_for_selector("#lx-src .chosen")
        p.wait_for_selector("#md math")
        widths("06阅读")
        act("train")
        p.click("[data-lux=tab][data-key=log]")
        act("variant")
        var = answer()
        assert var["kp"] == orig["kp"] and var["stem"] != orig["stem"]
        expect(p.locator(".lx-done")).to_contain_text("100%")
        act("map")
        p.wait_for_selector("#graph svg")
        widths("07光谱")
        act("list")
        expect(p.locator("#graph-list")).to_contain_text("1/2")
        act("draw")
        p.click("[data-lux=tab][data-key=new]")
        p.select_option("#lx-doc", "python-demo")
        expect(p.locator("#lx-kp")).to_contain_text("短路求值")
        widths("08练习中心")
        act("quick")
        answer("09Python")
        p.set_viewport_size(dict(width=390, height=844))
        p.evaluate(
            """()=>{for(const n of [0,1,2,3,4,0,1,4,2])document.querySelectorAll('.mobile-tab')[n].click()}"""
        )
        p.wait_for_timeout(500)
        expect(p.locator(".mobile-tab[aria-current=page]")).to_have_attribute(
            "data-view", "page-shop"
        )
        expect(p.locator("#page-shop")).to_be_visible()
        guest = b.new_page(viewport=dict(width=320, height=700))
        guest.goto(url + "#settings")
        guest.wait_for_selector("#theme-pick")
        guest.click("[data-lux=palette][data-key=slate]")
        guest.reload()
        expect(guest.locator("html")).to_have_attribute("data-palette", "slate")
        assert not errors, errors
        print("Showcase OK", location)
        b.close()
        server.should_exit = True
        thread.join(4)
