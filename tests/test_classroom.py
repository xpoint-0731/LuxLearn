"""Synthetic fixtures only, no real model calls or persistent demo records."""

import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app import app
from backend import exercises, storage, learning, practice
import demo


class Classroom(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, DEEPSEEK_KEY=""))
        self.enterContext(
            patch.object(storage, "DB", Path(tempfile.mkdtemp()) / "demo.sqlite3")
        )
        self.assertTrue(demo.seed("test-class-51"))
        self.client = self.enterContext(TestClient(app))
        self.login(demo.NAMES[0])

    def login(self, name):
        r = self.client.post("/api/auth/pwd", json=dict(name=name, pwd="test-class-51"))
        self.assertEqual(r.status_code, 200)
        return r.json()["uid"]

    def post(self, path, **data):
        res = self.client.post("/api/v1/" + path, json=data)
        self.assertEqual(res.status_code, 200, res.text[:100])
        return res.json()

    def test_classroom(self):
        self.assertFalse(demo.seed("untouched"))
        self.assertEqual(len(self.client.get("/api/notes").json()["notes"]), 6)
        for name in demo.NAMES:
            self.login(name)
            docs = self.client.get("/api/v1/materials").json()["materials"]
            self.assertEqual(len(docs), 3)
            for d in docs:
                r = self.post("practice", mid=d["id"])
                self.assertGreaterEqual(len(r["questions"]), 3)

    def test_exercises(self):
        for k in learning.fetch("test", "demo")["points"]:
            for level in (1, 2, 3):
                for index in range(28):
                    for kind in practice.KINDS:
                        q = exercises.local_question(k, kind, level, index)
                        self.assertNotIn("____", q["stem"])
                        self.assertNotIn("补全原文", q["stem"])
                        if kind == "单选":
                            self.assertEqual(len(set(q["options"])), 4)
                            self.assertIn(q["answer"], q["options"])
                            self.assertEqual(
                                set(q["options"]) - {q["answer"]}, set(q["feedback"])
                            )
                        if kind in ("填空", "计算"):
                            self.assertIsNotNone(practice.scalar(q["answer"]))
        for level in (1, 2, 3):
            for kind in practice.KINDS:
                paper = self.post("practice", count=10, level=level, kinds=[kind])
                self.assertEqual(len({q["stem"] for q in paper["questions"]}), 10)
                self.assertNotIn("answer", paper["questions"][0])

    def test_local_answers(self):
        expected = {
            "rate": [4, -1, 6],
            "power": [2, 5, 2],
            "continuity": [3, 1, 1],
            "product": [4, 7, 1],
            "corner": [-2, 4, -2],
        }
        for key, values in expected.items():
            for level, answer in enumerate(values, 1):
                self.assertEqual(exercises.calculus(key, level, 0)[1], answer)

    def test_no_blanks_and_mixed_paper(self):
        k = learning.fetch("test", "demo")["points"][0]
        valid = dict(
            kp=k["id"],
            quote=k["quote"],
            kind="计算",
            answer="12",
            stem="设 f(x)=3x²，求 f′(2)。",
            explanation="先求导得到 6x，再代入 2。",
        )
        for bad in [
            dict(stem="补全原文：导数是____变化率。"),
            dict(quote="编造的来源"),
            dict(answer="不确定"),
        ]:
            with patch(
                "backend.practice.ask",
                return_value={"questions": [valid, dict(valid, **bad)]},
            ):
                q = self.post("practice", kinds=["计算"], consent=True, count=3)
                self.assertEqual(
                    [x["engine"] for x in q["questions"]],
                    ["DeepSeek", "本地题库", "本地题库"],
                )
                self.assertTrue(q["notice"])

    def test_no_key_and_no_consent(self):
        with patch("urllib.request.urlopen") as network:
            for agree, label in [(False, "未勾选"), (True, "未配置")]:
                a = self.post(
                    "assistant",
                    materialId="demo",
                    source="s5",
                    question="为什么不可导？",
                    consent=agree,
                )
                self.assertIn(label, a["notice"])
                self.assertIn("斜率", a["reply"])
            self.assertIn("未配置", self.post("practice", consent=True)["notice"])
            network.assert_not_called()

    def test_review_and_timeout(self):
        q = self.post("practice", kinds=["简答"], count=3)
        with (
            patch.dict(os.environ, DEEPSEEK_KEY="synthetic"),
            patch("urllib.request.urlopen", side_effect=TimeoutError) as network,
        ):
            r = self.post(
                "practice/" + q["id"] + "/submit",
                answers={str(i): "示例作答" for i in range(3)},
                consent=True,
            )
            self.assertIn("超时", r["notice"])
            self.assertEqual(r["valid"], 0)
            self.assertEqual(network.call_count, 1)

    def test_partial_document(self):
        d = learning.fetch("test", "demo")
        rows = d["sources"][2:3]
        pts = [dict(d["points"][2], id="ks1")]
        result = learning.merge_section(d, rows, dict(points=pts, summary="新内容"))
        self.assertEqual(
            [x["id"] for x in result["points"]], [x["id"] for x in d["points"]]
        )
        self.assertIn(d["summary"], result["summary"])
        self.assertEqual(result["points"][3], d["points"][3])
