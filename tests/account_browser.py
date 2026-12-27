"""Run separately: python tests/account_browser.py (requires Playwright + Edge)."""

import os, sys, tempfile, threading, socket

from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import uvicorn


root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
location = Path(tempfile.mkdtemp(prefix="lux-account-"))
os.environ.update(
    LUX_STORAGE_DIR=str(location),
    LUX_UPLOAD_DIR=str(location / "uploads"),
    DEEPSEEK_KEY="",
)
print(location)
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
        p.on("pageerror", lambda e: (print("JS", e), errors.append(str(e))))
        p.set_viewport_size(dict(width=1440, height=1000))
        p.goto(url + "#market")
        p.wait_for_selector(".market-row")
        p.click("#top-account")
        p.fill("#lg-name", demo.NAMES[1])
        p.fill("#lg-pwd", "synthetic-class")
        p.click("#auth-submit")
        p.wait_for_selector("#login-mask", state="hidden")
        p.click("#top-account")
        p.wait_for_selector("#mine-list .study-entry")
        for _ in range(3):
            p.evaluate(
                "localStorage.removeItem('uid_v1');localStorage.removeItem('nick_v1')"
            )
            p.reload()
            expect(p.locator("#me-nick")).to_contain_text(demo.NAMES[1])
        print("refresh OK")
        p.click(".account-gear")
        p.select_option("#theme-pick", "dark")
        logos = []
        for key in ["forest", "blue", "clay", "violet", "slate"]:
            p.click(f"[data-lux=palette][data-key={key}]")
            p.wait_for_timeout(350)
            logos.append(
                p.evaluate(
                    "[getComputedStyle(document.querySelector('.brand-ray')).color,document.querySelector('.mobile-brand img').src]"
                )
            )
        assert all(len(set(col)) == 5 for col in zip(*logos)), [x[0] for x in logos]
        p.goto(url + "#account")
        p.reload()
        p.wait_for_selector("#mine-list .study-entry")
        for w in [1440, 1024, 768, 430, 390, 375, 320]:
            p.set_viewport_size(dict(width=w, height=1040 if w > 780 else 844))
            p.wait_for_timeout(450)
            boxes = p.evaluate(
                """()=>['.me-hero,.account-tools,.wallet,#page-me>.card,#page-me>.btn.ghost','#mine-list .study-entry'].map(sel=>[...document.querySelectorAll(sel)].filter(e=>e.offsetWidth).map(e=>{const r=e.getBoundingClientRect();return [r.left,r.right]}))"""
            )
            print(w, boxes[0][:3], boxes[1])
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if w == 1440:
                delta = p.evaluate(
                    """()=>{const n=document.querySelector('.rail-nav');return n.querySelector('[aria-current]').getBoundingClientRect().top-n.getBoundingClientRect().top-new DOMMatrix(getComputedStyle(n,'::before').transform).m42}"""
                )
                print("rail offset", delta)
                assert abs(delta) < 1
            if w > 780:
                assert all(max(c) - min(c) < 1 for c in zip(*boxes[0])), boxes
            edges = [b[1] for b in boxes[1]]
            assert len(edges) >= 2 and max(edges) - min(edges) < 1
            if w in (1440, 390):
                p.screenshot(path=str(location / f"account-{w}.png"), full_page=w > 780)

        def answers(page, root):
            for i, (q, a) in enumerate([("place", "小松林"), ("dish", "雪花糕")]):
                page.locator(root + " select").nth(i).select_option(q)
                page.locator(root + " fieldset input").nth(i).fill(a)

        p.click("#set-security")
        p.fill("#security-pwd", "synthetic-class")
        answers(p, "#security-editor")
        p.click("#d-ops .d-ok")
        p.wait_for_selector("#mask", state="hidden")
        g = b.new_page(viewport=dict(width=375, height=740))
        g.set_default_timeout(5000)
        g.goto(url + "#account")
        g.click('#lg-pane-pwd .auth-link:has-text("忘记密码")')
        g.fill("#rs-name", demo.NAMES[1])
        answers(g, "#reset-security")
        g.fill("#rs-pwd", "new-synthetic")
        g.click("#lg-pane-reset .primary")
        expect(g.locator("#lg-tip")).to_contain_text("密码已重置")
        p.reload()
        p.wait_for_selector("#login-mask")
        g.fill("#lg-pwd", "new-synthetic")
        g.uncheck("#remember-login")
        g.click("#auth-submit")
        g.wait_for_selector("#login-mask", state="hidden")
        g.reload()
        expect(g.locator("#top-who")).to_have_text(demo.NAMES[1])
        assert not errors, errors
        print("account recovery, session revocation and refresh OK")
        b.close()
    server.should_exit = True
    thread.join(4)
