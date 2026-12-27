"""Synthetic fixtures only, no real model calls or persistent demo records."""

import json, os, tempfile, unittest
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

    def test_classroom_derivative_rotation(self):
        self.login(demo.NAMES[1])
        catalog = self.client.get("/api/v1/materials").json()
        mid = catalog["published"]["classroom1"]
        points = {k["id"]: k for k in self.client.get(f"/api/v1/knowledge/{mid}").json()}
        covered = set()
        for offset in range(28):
            with patch("backend.practice.random.randrange", return_value=offset):
                paper = self.post("practice", mid=mid, count=3, kinds=["单选", "判断", "填空", "简答", "计算"])
            with storage.sql() as c:
                items = json.loads(c.execute("select questions from papers where id=?", (paper["id"],)).fetchone()[0])
            self.assertEqual(len({q["template"] for q in items}), 3)
            self.assertEqual(len({q["kp"] for q in items}), 3)
            for q in items:
                covered.add(q["kp"])
                self.assertEqual(q["source"], points[q["kp"]]["source"])
                self.assertIn(q["quote"], demo.PACKS[0][4])
                if q["options"]:
                    self.assertEqual(q["options"].count(q["answer"]), 1)
        self.assertEqual(covered, set(points))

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

    def short_set(self):
        q = self.post("practice", kinds=["简答"], count=3)
        return "practice/" + q["id"], {str(i): f"合成作答{i}" for i in range(3)}

    def test_grade_submit_partial_then_supplement(self):
        route, answers = self.short_set()
        with patch(
            "backend.practice.ask",
            side_effect=[
                {
                    "comments": {
                        "Q2": {"comment": "理由充分"},
                        "Q1": " ",
                        "Q0": "遗漏反例",
                    }
                },
                {"comments": {"Q1": "建议写出左右极限"}},
            ],
        ) as model:
            first = self.post(route + "/submit", answers=answers, consent=True)
            self.assertEqual(
                [x["comment"] for x in first["results"]], ["遗漏反例", "", "理由充分"]
            )
            self.assertEqual((first["aiGraded"], first["aiTotal"]), (2, 3))
            self.assertTrue(first["notice"])
            self.assertEqual(
                first, self.post(route + "/submit", answers={}, consent=True)
            )
            second = self.post(route + "/grade", consent=True)
            self.assertEqual(second["aiGraded"], 3)
            self.assertEqual(second, self.post(route + "/grade", consent=True))
            self.assertEqual(model.call_count, 2)
            rows = json.loads(model.call_args.args[1])
            self.assertEqual([x["qid"] for x in rows], ["Q1"])
            self.assertEqual(
                set(rows[0]), {"qid", "stem", "quote", "reference", "scoring", "user"}
            )
            self.assertEqual(rows[0]["user"], answers["1"])
            self.assertEqual((second["reward"], second["valid"]), (0, 0))
            self.assertEqual(second, self.post(route + "/submit", answers={}))
        log = self.client.get("/api/v1/review").json()
        self.assertEqual(len(log), 3)
        self.assertEqual(log[1]["comment"], "建议写出左右极限")
        self.assertTrue(
            all(
                k["total"] == 0
                for k in self.client.get("/api/v1/knowledge/demo").json()
            )
        )

    def test_consent_and_historical_grading(self):
        route, answers = self.short_set()
        with patch(
            "backend.practice.ask", return_value={"comments": {"Q1": "概念准确"}}
        ) as model:
            local = self.post(route + "/submit", answers=answers)
            self.assertIn("未授权", local["notice"])
            aid = local["results"][1]["id"]
            url = "/api/v1/practice/history/grade"
            self.assertEqual(
                self.client.post(
                    url, json={"attemptId": aid, "consent": 1}
                ).status_code,
                422,
            )
            self.login(demo.NAMES[1])
            self.assertEqual(
                self.client.post(
                    url, json={"attemptId": aid, "consent": True}
                ).status_code,
                404,
            )
            self.assertEqual(
                self.client.post(
                    "/api/v1/" + route + "/grade", json={"consent": True}
                ).status_code,
                404,
            )
            self.login(demo.NAMES[0])
            model.assert_not_called()
            graded = self.post("practice/history/grade", attemptId=aid, consent=True)
            self.assertEqual(graded["aiGraded"], 1)
            self.assertEqual(graded["results"][1]["comment"], "概念准确")
            self.assertEqual(len(json.loads(model.call_args.args[1])), 1)
            self.assertEqual(
                graded, self.post("practice/history/grade", attemptId=aid, consent=True)
            )
            model.assert_called_once()

    def test_mixed_no_objective_submission_and_invalid_ids(self):
        q = self.post("practice", kinds=["判断", "简答"], count=5)
        answers = {
            v["qid"]: "正确" if v["kind"] == "判断" else "简答内容"
            for v in q["questions"]
        }
        with patch(
            "backend.practice.ask", return_value={"comments": {"Q99": "错误编号"}}
        ) as model:
            r = self.post(
                "practice/" + q["id"] + "/submit", answers=answers, consent=True
            )
            self.assertEqual(r["aiGraded"], 0)
            self.assertGreater(r["valid"], 0)
            self.assertTrue(r["notice"])
            rows = json.loads(model.call_args.args[1])
            self.assertTrue(rows)
            self.assertTrue(all(x["user"] == "简答内容" for x in rows))
            q = self.post("practice", kinds=["判断"], count=3)
            r = self.post(
                "practice/" + q["id"] + "/submit",
                answers={str(i): "正确" for i in range(3)},
                consent=True,
            )
            self.assertEqual(r["aiTotal"], 0)
            model.assert_called_once()

    def test_grade_in_flight(self):
        route, answers = self.short_set()

        def during(*args, **kwargs):
            self.assertEqual(
                self.client.post(
                    "/api/v1/" + route + "/grade", json={"consent": True}
                ).status_code,
                409,
            )
            self.assertEqual(
                self.post(route + "/submit", answers=answers, consent=True)["aiGraded"],
                0,
            )
            return {"comments": {"Q0": "好"}}

        with patch("backend.practice.ask", side_effect=during) as model:
            self.assertEqual(
                self.post(route + "/submit", answers=answers, consent=True)["aiGraded"],
                1,
            )
            model.assert_called_once()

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
