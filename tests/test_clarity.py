"""Classroom regressions: isolated synthetic accounts and mock AI only."""

import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import clarity, learning, storage
from backend.app import app


class Clarity(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, DEEPSEEK_KEY="", LUX_REVIEW_AI="0"))
        self.enterContext(
            patch.object(storage, "DB", Path(tempfile.mkdtemp()) / "clarity.db")
        )
        self.a = self.enterContext(TestClient(app))
        self.b = self.enterContext(TestClient(app))
        self.uid = self.post(self.a, "auth/register", name="卖方", pwd="synthetic")[
            "uid"
        ]
        self.bid = self.post(self.b, "auth/register", name="买方", pwd="synthetic")[
            "uid"
        ]

    def post(self, c, path, **payload):
        r = c.post("/api/" + path, json=payload)
        self.assertEqual(r.status_code, 200, r.text[:200])
        return r.json()

    def note(self, **args):
        return self.post(
            self.a,
            "notes",
            uid=self.uid,
            title="课堂复习",
            price=8,
            content="第一章复习笔记",
            **args,
        )["note"]

    pairs = [
        dict(question="place", answer="小松林"),
        dict(question="dish", answer="雪花糕"),
    ]

    def test_question_recovery(self):
        r = self.post(
            self.a,
            "auth/register",
            name="密保测试",
            pwd="synthetic",
            answers=self.pairs,
        )
        self.assertIsNone(r["recover"])
        with storage.sql() as c:
            account = storage.read(c)["accounts"]["密保测试"]
            self.assertNotIn("小松林", str(account))
            self.assertNotIn("rec", account)
        change = dict(name="密保测试", pwd="new-synthetic")
        self.assertEqual(
            self.b.post(
                "/api/auth/reset", json=dict(**change, answers=self.pairs[:1])
            ).status_code,
            400,
        )
        self.post(self.b, "auth/reset", **change, answers=self.pairs[::-1])
        self.assertFalse(self.a.get("/api/v1/session").json()["uid"])
        self.assertEqual(self.post(self.a, "auth/pwd", **change)["uid"], r["uid"])

    def test_recovery_change_and_limit(self):
        path = "/api/v1/account/recovery"
        self.assertEqual(
            self.a.post(
                path, json=dict(pwd="not-current", answers=self.pairs)
            ).status_code,
            400,
        )
        self.post(self.a, "v1/account/recovery", pwd="synthetic", answers=self.pairs)
        with storage.sql() as c:
            self.assertNotIn("rec", storage.read(c)["accounts"]["卖方"])
        for status in [400] * 5 + [429]:
            r = self.b.post(
                "/api/auth/reset",
                json=dict(name="卖方", pwd="synthetic2", rec="INVALID"),
            )
            self.assertEqual(r.status_code, status)
        self.assertEqual(self.a.get("/api/v1/session").json()["uid"], self.uid)

    def test_session_modes(self):
        for remember in (True, False):
            with patch.dict(os.environ, LUX_SESSION_COOKIE="demo_a"):
                r = self.a.post(
                    "/api/auth/pwd",
                    json=dict(name="买方", pwd="synthetic", remember=remember),
                )
                header = r.headers["set-cookie"]
                self.assertIn("HttpOnly", header)
                self.assertEqual("Max-Age=604800" in header, remember)
                session = self.a.get("/api/v1/session")
                self.assertIn("no-store", session.headers["cache-control"])
                self.assertEqual(session.json()["uid"], self.bid)
            self.assertEqual(self.a.get("/api/v1/session").json()["uid"], self.uid)
        self.assertEqual(self.a.post("/api/auth/code", json={}).status_code, 404)

    def test_legacy_label(self):
        d = learning.document(
            "Python",
            "定义：字符串是字符的有序集合。\n性质：字符串乘法表示重复。\n定义：逻辑与采用短路求值。\n公式：循环遇到 break 退出。",
            {},
        )
        pts = d["points"]
        self.assertEqual(len(set(k["name"] for k in pts)), 4)
        pts[2]["name"] = "定义"
        clarity.relabel(d)
        self.assertIn("短路", pts[2]["name"])
        self.assertEqual(pts[2]["id"], "ks3")

    def test_code_and_single_answer(self):
        self.assertFalse(
            clarity.valid_code("阅读代码：s = 0 for i in range(1,8): break")
        )
        self.assertFalse(
            clarity.valid_code(
                '最后打印的变量是什么？\n```python\nx = 5\nx = "5"\ny = x * 2\n```'
            )
        )
        self.assertTrue(
            clarity.valid_code('判断类型\n```python\nx = 5\nx = "5"\ny = x * 2\n```')
        )
        self.assertFalse(
            clarity.distinct_options(
                ['"55"', '"5"重复两次后得到字符串"55"，即 y = "55"', "5", "10"]
            )
        )
        self.assertFalse(clarity.distinct_options(['"55"', "'55'", "5", "10"]))
        self.assertTrue(clarity.distinct_options(['"55"', "55", "5", "10"]))
        self.assertFalse(clarity.is_change("求 f(3) 的值", "请计算 f(3) 的值。"))

    def test_python_option_ids(self):
        d = self.post(
            self.a,
            "v1/materials",
            title="Python",
            content="定义：字符串乘法表示重复。\n定义：逻辑与短路求值。\n性质：循环语句中 break 退出循环。",
        )["material"]
        q = self.post(self.a, "v1/practice", mid=d["id"], kinds=["单选"], count=3)
        self.assertEqual(len(q["questions"]), 3)
        for x in q["questions"]:
            self.assertNotIn("answer", x)
            self.assertIn("```python\n", x["stem"])
            self.assertTrue(clarity.valid_code(x["stem"]))
            self.assertTrue(clarity.distinct_options(x["options"]))
        r = self.post(
            self.a,
            "v1/practice/" + q["id"] + "/submit",
            format="option-id",
            answers={x["qid"]: x["optionIds"][0] for x in q["questions"]},
        )
        self.assertEqual(r["valid"], 3)
        self.assertEqual(r["results"][0]["given"], q["questions"][0]["options"][0])

    def test_redo_and_variant(self):
        def run(**args):
            q = self.post(self.a, "v1/practice", kinds=["计算"], count=3, **args)
            with storage.sql() as c:
                items = json.loads(
                    c.execute(
                        "select questions from papers where id=?", (q["id"],)
                    ).fetchone()[0]
                )
            return self.post(
                self.a,
                "v1/practice/" + q["id"] + "/submit",
                answers={x["qid"]: x["answer"] if args else "999999" for x in items},
            )["results"][0]

        root = run()
        redo = run(retry=root["id"])
        alt = run(retry=root["id"], variant=True)
        self.assertEqual(redo["mode"], "redo")
        self.assertEqual(root["stem"], redo["stem"])
        self.assertNotIn("验证通过", redo["reason"])
        self.assertEqual(alt["rootAttempt"], root["id"])
        self.assertEqual(alt["kp"], root["kp"])
        self.assertNotEqual(alt["stem"], root["stem"])
        self.assertIn("验证通过", alt["reason"])

    def test_variant_chain_does_not_recycle(self):
        seen = set()
        retry = {}
        for _ in range(7):
            with patch("backend.practice.random.randrange", return_value=0):
                q = self.post(
                    self.a,
                    "v1/practice",
                    mid="python-demo",
                    kp="ks1",
                    kinds=["单选"],
                    count=3,
                    **retry,
                )
            x = q["questions"][0]
            self.assertNotIn(clarity.fingerprint(x["stem"]), seen)
            seen.add(clarity.fingerprint(x["stem"]))
            result = self.post(
                self.a,
                "v1/practice/" + q["id"] + "/submit",
                answers={
                    v["qid"]: next(o for o in v["options"] if o.startswith("int:"))
                    for v in q["questions"]
                },
            )["results"][0]
            self.assertFalse(result["correct"])
            retry = dict(retry=result["id"], variant=True)
        r = self.a.post("/api/v1/practice", json={"mid": "python-demo", **retry})
        self.assertEqual(r.status_code, 422)
        self.assertIn("未找到条件确实不同", r.text)

    def test_three_topic_rotation(self):
        for mid in ("demo", "python-demo"):
            for offset in range(28):
                with patch("backend.practice.random.randrange", return_value=offset):
                    q = self.post(self.a, "v1/practice", mid=mid, count=3)
                with storage.sql() as c:
                    items = json.loads(
                        c.execute(
                            "select questions from papers where id=?", (q["id"],)
                        ).fetchone()[0]
                    )
                self.assertEqual(len({x["kp"] for x in items}), 3)
                self.assertEqual(len({x["template"] for x in items}), 3)
                for x in items:
                    if x["options"]:
                        self.assertIn(x["answer"], x["options"])
                        self.assertTrue(clarity.distinct_options(x["options"]))

    def test_single_repetition_source_does_not_teach_join(self):
        point = dict(id="s1", quote="定义：字符串乘法表示重复。", source="s1")
        for i in range(7):
            q = clarity.python_question(point, "单选", i, 1)
            self.assertEqual(q["template"], "repeat")
            self.assertEqual(q["answer"], 'str: "' + str(i + 2) * 2 + '"')

    def test_focused_templates(self):
        q = self.post(
            self.a, "v1/practice", mid="python-demo", kp="ks1", count=3, kinds=["单选"]
        )
        with storage.sql() as c:
            items = json.loads(
                c.execute(
                    "select questions from papers where id=?", (q["id"],)
                ).fetchone()[0]
            )
        self.assertEqual({x["kp"] for x in items}, {"ks1"})
        self.assertEqual({x["template"] for x in items}, {"join", "repeat", "rebind"})
        q = self.post(
            self.a, "v1/practice", mid="python-demo", kp="ks2", count=3, kinds=["单选"]
        )
        self.assertEqual(len(q["questions"]), 1)

    def test_dispute(self):
        q = self.post(self.a, "v1/practice", kinds=["计算"], count=3)
        r = self.post(
            self.a,
            "v1/practice/" + q["id"] + "/submit",
            answers={str(i): "99999" for i in range(3)},
        )
        x = r["results"][0]
        route = "v1/review/" + str(x["id"]) + "/flag"
        self.assertEqual(
            self.b.post("/api/" + route, json={"reason": "反馈"}).status_code, 404
        )
        for _ in range(2):
            self.assertEqual(self.post(self.a, route, reason="题目存疑")["valid"], 2)
        self.assertEqual(len(storage.load_db()["reports"]), 1)
        self.assertEqual(
            sum(k["total"] for k in self.a.get("/api/v1/knowledge/demo").json()), 2
        )

        with patch("backend.app.OWNER_UID", self.bid):
            report = self.b.get("/api/reports?uid=" + self.bid).json()["reports"][0]
            self.assertNotIn("given", report["item"])
            route = "v1/reports/" + report["id"] + "/resolve"
            self.assertEqual(
                self.a.post(
                    "/api/" + route, json={"decision": "restore", "reason": "示例"}
                ).status_code,
                403,
            )
            self.post(self.b, route, decision="restore", reason="标答唯一")
            self.assertEqual(
                sum(k["total"] for k in self.a.get("/api/v1/knowledge/demo").json()), 3
            )

    def test_python_truth(self):
        point = learning.fetch(self.uid, "python-demo")["points"][1]
        for i in range(28):
            q = clarity.python_question(point, "判断", i, 1)
            expected = "False True" if i % 2 == 0 else "False False"
            self.assertEqual(expected in q["stem"], q["answer"] == "正确")

    def test_simultaneous_paper_buyers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        nid = self.note(medium="paper")["id"]
        c = self.enterContext(TestClient(app))
        uid = self.post(c, "auth/register", name="买家二", pwd="synthetic")["uid"]
        barrier = Barrier(2)

        def attempt(pair):
            client, buyer = pair
            barrier.wait(timeout=10)
            return client.post(
                "/api/notes/" + nid + "/buy", json={"uid": buyer}
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(
                sorted(executor.map(attempt, [(c, uid), (self.b, self.bid)])),
                [200, 409],
            )
        self.assertEqual(len(storage.load_db()["transactions"]), 1)

    def test_formulas(self):
        v = self.post(
            self.a,
            "v1/formulas",
            expressions=["$x^2$", "$$\\frac{a}{b}$$", "<i>无公式</i>"],
        )["html"]
        self.assertIn("msup", v[0])
        self.assertIn("mfrac", v[1])
        self.assertFalse(v[2])
        self.assertIn("$x$", learning.render({"text": "`$x$`"})["html"])

    def test_assistant_context(self):
        with patch(
            "backend.learning.ask", return_value={"reply": "换一个例子"}
        ) as mock:
            self.post(
                self.a,
                "v1/assistant",
                context=[dict(q="旧问题", a="上一轮")],
                question="再来一个",
                consent=True,
            )
            self.assertEqual(
                mock.call_args.kwargs["dialogue"]["history"][0]["a"], "上一轮"
            )

    def test_exercise_code_consistency(self):
        code = "```python\nfor i in range(3):\n    for j in range(2):\n        break\n    else:\n        print(i)\n```\n"
        self.assertFalse(
            clarity.coherent_exercise(code + "内外层 for 的 else 为什么不同？")
        )
        self.assertTrue(clarity.coherent_exercise(code + "内层 else 是否执行？"))
        self.assertFalse(clarity.coherent_exercise("```python\nif x = 1:\n```"))

    def test_dialogue_latest_turn_and_citations(self):
        args = dict(
            materialId="demo",
            source="s1",
            selection="背景题：是非题。我的回答：是",
            question="别评价我，只举反例",
            consent=True,
            context=[dict(q="上次提问", a="上次解释")],
        )
        with patch(
            "backend.provider.chat",
            return_value=json.dumps(dict(reply="新例子", scope="extension")),
        ) as model:
            r = self.post(self.a, "v1/assistant", **args)
            messages = model.call_args.args[0]
            self.assertEqual(messages[-1], dict(role="user", content=args["question"]))
            self.assertEqual(messages[-2], dict(role="assistant", content="上次解释"))
            self.assertIn(args["selection"], messages[1]["content"])
            self.assertIn("拓展", r["notice"])
            self.assertFalse(r["source"])
            model.return_value = json.dumps(
                dict(
                    reply="不可靠", scope="extension", source="s1", quote="不存在的引用"
                )
            )
            self.assertNotEqual(
                self.post(self.a, "v1/assistant", **args)["engine"], "DeepSeek"
            )
            self.assertEqual(
                self.a.post(
                    "/api/v1/assistant", json=dict(args, selection="字" * 2001)
                ).status_code,
                422,
            )
            self.assertEqual(model.call_count, 2)

    def test_public_review_and_group_visibility(self):
        with (
            patch.dict(os.environ, LUX_REVIEW_AI="1", LUX_REVIEW_IMAGES="1"),
            patch("backend.provider.ask", return_value={"risk": "pass"}) as ai,
            patch("backend.app.OWNER_UID", self.bid),
        ):
            n = self.note(reviewConsent=True)
            self.assertEqual(self.b.get("/api/notes").json()["notes"][0]["id"], n["id"])
            g = self.post(
                self.a, "groups", uid=self.uid, name="合成学习组", desc="群组介绍"
            )["group"]
            self.assertEqual(g["reviewState"], "pending")
            self.assertNotIn(g["id"], str(self.a.get("/api/groups").json()))
            ai.assert_called_once()
            with patch("backend.app.UPLOAD_DIR", storage.DB.parent):
                uploaded = self.a.post(
                    "/api/upload",
                    files={"f": ("review.png", b"synthetic", "image/png")},
                ).json()["name"]
                image_note = self.note(images=[uploaded], reviewConsent=True)
                self.assertEqual(image_note["reviewState"], "pending")
                guest = self.enterContext(TestClient(app))
                for state, code in [("pending", 404), ("live", 200), ("hidden", 404)]:
                    if state != "pending":
                        self.post(
                            self.b,
                            "v1/moderation/note/" + image_note["id"],
                            state=state,
                            reason="图片复核",
                        )
                    self.assertEqual(guest.get("/up/" + uploaded).status_code, code)
                    self.assertEqual(self.b.get("/up/" + uploaded).status_code, 200)
            ai.return_value = {
                "risk": "review",
                "reason": "需核对",
                "evidence": "学习组",
            }
            self.assertEqual(
                self.post(
                    self.a,
                    "groups",
                    uid=self.uid,
                    name="另一学习组",
                    reviewConsent=True,
                )["group"]["reviewState"],
                "pending",
            )
            path = "v1/moderation/group/" + g["id"]
            self.assertEqual(
                self.a.post(
                    "/api/" + path, json=dict(state="live", reason="测试")
                ).status_code,
                403,
            )
            for state in ("live", "hidden", "live"):
                self.post(self.b, path, state=state, reason="测试")
                self.assertEqual(
                    g["id"] in str(self.a.get("/api/groups").json()), state == "live"
                )
            self.assertEqual(self.a.get("/api/me/" + self.uid).json()["points"], 50)

    def test_reported_message_only(self):
        with (
            patch("backend.app.OWNER_UID", self.uid),
            patch("backend.provider.ask") as model,
        ):
            for text in ["未举报的消息", "测试举报内容"]:
                self.post(self.a, "msg", uid=self.uid, toUid=self.bid, text=text)
            route = "/api/msg/" + self.bid + "/" + self.uid
            msgs = self.b.get(route).json()["msgs"]
            mid = msgs[1]["id"]
            self.post(
                self.b,
                "report",
                type="message",
                uid=self.bid,
                targetId=mid,
                reason="复核",
            )
            r = self.a.get("/api/reports?uid=" + self.uid).json()
            self.assertNotIn("未举报的消息", str(r))
            self.assertIn("测试举报内容", str(r))
            self.assertEqual(
                self.a.post(
                    "/api/v1/moderation/message/" + msgs[0]["id"],
                    json=dict(state="hidden", reason="复核"),
                ).status_code,
                404,
            )
            for state in ["hidden", "live"]:
                self.post(
                    self.a, "v1/moderation/message/" + mid, state=state, reason="复核"
                )
                for path in [route, "/api/msg/inbox/" + self.bid]:
                    self.assertEqual(
                        "测试举报内容" in str(self.b.get(path).json()), state == "live"
                    )
            model.assert_not_called()

    def test_plans(self):
        exam = (date.today() + timedelta(days=2)).isoformat()
        r = self.post(self.a, "v1/plan-draft", exam=exam, minutes=30)
        self.assertEqual(len(r["lines"]), 2)
        self.assertEqual(r["engine"], "本地计划")
        self.assertEqual(self.a.get("/api/v1/tasks").json(), [])
        self.post(self.a, "v1/tasks", lines=r["lines"])
        self.assertEqual(len(self.a.get("/api/v1/tasks").json()), 2)
        self.assertEqual(self.b.get("/api/v1/tasks").json(), [])
        with patch(
            "backend.provider.ask",
            return_value={"lines": ["导数定义：做一题", "复述导数定义"]},
        ):
            self.assertEqual(
                self.post(self.a, "v1/plan-draft", exam=exam, minutes=20, consent=True)[
                    "engine"
                ],
                "DeepSeek",
            )

    def test_paper_stock(self):
        n = self.note(medium="paper")
        path = "notes/" + n["id"] + "/buy"
        t = self.post(self.b, path, uid=self.bid)["tid"]
        c = self.enterContext(TestClient(app))
        uid = self.post(c, "auth/register", name="另一位", pwd="synthetic")["uid"]
        self.assertEqual(c.post("/api/" + path, json={"uid": uid}).status_code, 409)
        self.post(self.b, "transactions/" + t + "/cancel", uid=self.bid)
        t2 = self.post(c, path, uid=uid)["tid"]
        with patch("backend.market_rules.time.time", return_value=9999999999):
            db = storage.load_db()
            from backend.market_rules import expire

            expire(db)
            self.assertEqual(db["transactions"][-1]["status"], "cancelled")
        for _ in range(2):
            self.post(c, "transactions/" + t2 + "/pay", uid=uid)
        self.assertEqual(self.a.get("/api/notes").json()["notes"], [])
        self.assertFalse(self.a.get("/api/hot-notes").json()["notes"])
        self.assertEqual(
            self.b.post("/api/" + path, json={"uid": self.bid}).status_code, 409
        )
        self.assertEqual(self.a.get("/api/me/" + self.uid).json()["balance"], 7.68)

    def test_screen_and_restore(self):
        with (
            patch.dict(os.environ, LUX_REVIEW_AI="1"),
            patch("backend.provider.ask", return_value={}) as ai,
            patch("backend.app.OWNER_UID", self.uid),
        ):
            note = self.note(reviewConsent=True)
            ai.assert_called_once()
            self.assertEqual(note["reviewState"], "pending")
            self.assertFalse(self.b.get("/api/notes").json()["notes"])
            path = "notes/" + note["id"] + "/moderate"
            self.assertEqual(
                self.b.post(
                    "/api/" + path, json=dict(uid=self.bid, state="live")
                ).status_code,
                403,
            )
            for state in ("live", "hidden", "live"):
                self.post(self.a, path, uid=self.uid, state=state, reason="测试复核")
                self.assertEqual(
                    bool(self.b.get("/api/notes").json()["notes"]), state == "live"
                )
            self.assertEqual(
                len(self.a.get("/api/reports?uid=" + self.uid).json()["audit"]), 3
            )
