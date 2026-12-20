"""Isolated synthetic data only. No access to production records or model keys."""

import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app import app
from backend import storage, learning, practice, provider
import luxlink


def sample_pdf(text=True):
    data = (
        b"BT /F1 14 Tf 50 670 Td (Derivative: rate of change.) Tj 0 -26 Td (Limit: value approached.) Tj ET"
        if text
        else b""
    )
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 510 740] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, raw in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + raw + b"\nendobj\n"
    return (
        out
        + b"xref\n0 6\n0000000000 65535 f \n"
        + b"".join(b"%010d 00000 n \n" % x for x in offsets)
        + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % len(out)
    )


class Fold(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp(prefix="lux-test-"))
        self.enterContext(patch.dict(os.environ, DEEPSEEK_KEY=""))
        self.enterContext(patch.object(storage, "DB", self.path / "unit.db"))
        self.enterContext(patch.object(learning, "files", self.path / "pdf"))
        self.a = self.enterContext(TestClient(app))
        self.b = self.enterContext(TestClient(app))
        self.uid = self.register(self.a, "测试甲")
        self.other = self.register(self.b, "测试乙")

    def register(self, c, name):
        return self.post(c, "auth/register", name=name, pwd="synthetic123")["uid"]

    def post(self, c, path, **p):
        r = c.post("/api/" + path, json=p)
        self.assertEqual(r.status_code, 200, (path, r.text[:160]))
        return r.json()

    def make(self, c):
        return self.post(
            c,
            "v1/materials",
            title="导数复习",
            subject="高等数学",
            content=learning.SAMPLE,
        )["material"]

    def publish(self, c, uid, d, kind="sell"):
        return self.post(
            c,
            "notes",
            uid=uid,
            title="高数复习",
            content="公开简介",
            price=10,
            type=kind,
            materialId=d["id"],
            version=d["version"],
            share=True,
        )["note"]["id"]

    def test_session(self):
        d = self.make(self.a)
        self.assertEqual(self.b.get("/api/v1/materials/" + d["id"]).status_code, 404)
        self.assertEqual(self.b.get("/api/me/" + self.uid).status_code, 403)
        self.post(self.a, "auth/logout")
        self.assertEqual(self.a.get("/api/v1/materials").status_code, 401)
        self.assertEqual(
            self.post(self.a, "auth/pwd", name="测试甲", pwd="synthetic123")["uid"],
            self.uid,
        )

    def test_delivery(self):
        d = self.make(self.a)
        nid = self.publish(self.a, self.uid, d)
        self.assertNotIn("瞬时变化率", self.b.get("/api/notes").text)
        tx = self.post(self.b, "notes/" + nid + "/buy", uid=self.other)["tid"]
        self.assertEqual(
            tx, self.post(self.b, "notes/" + nid + "/buy", uid=self.other)["tid"]
        )
        for _ in range(2):
            self.post(self.b, "transactions/" + tx + "/pay", uid=self.other)
        self.assertEqual(
            self.a.patch(
                "/api/v1/materials/" + d["id"], json={"version": 1, "title": "更新标题"}
            ).status_code,
            200,
        )
        rows = self.b.get("/api/v1/materials").json()["materials"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], d["title"])
        self.assertNotEqual(rows[0]["id"], d["id"])
        for _ in range(2):
            self.post(
                self.a,
                "shop/redeem",
                uid=self.uid,
                goodsId="indexsticker",
                coinUse=10,
                requestId="only1",
            )
        self.assertEqual(len(self.a.get("/api/shop/orders").json()["orders"]), 1)

    def test_swap(self):
        a = self.publish(self.a, self.uid, self.make(self.a), "swap")
        b = self.publish(self.b, self.other, self.make(self.b), "swap")
        sid = self.post(self.a, "swap", uid=self.uid, fromNote=a, toNote=b)["swap"][
            "id"
        ]
        self.post(self.b, "swap/" + sid + "/accept", uid=self.other)
        for c in (self.a, self.b):
            self.assertEqual(len(c.get("/api/v1/materials").json()["materials"]), 2)

    def test_pdf(self):
        for text in [False, True]:
            r = self.a.post(
                "/api/v1/materials/pdf",
                files={"file": ("math.pdf", sample_pdf(text), "application/pdf")},
            )
            self.assertEqual(r.status_code, 200 if text else 422, r.text[:130])
        d = r.json()["material"]
        self.assertTrue(d["sources"][0]["boxes"])
        path = "/api/v1/sources/" + d["id"] + "?page=1"
        self.assertEqual(self.b.get(path).status_code, 404)
        self.assertTrue(self.a.get(path).content.startswith(b"\x89PNG"))

    def test_wrong_variant(self):
        d = self.make(self.a)
        mid = d["id"]
        q = self.post(self.a, "v1/practice", mid=mid, kinds=["判断"], count=5)
        self.assertEqual(len(q["questions"]), 5)
        self.assertNotIn("answer", q["questions"][0])
        route = "v1/practice/" + q["id"] + "/submit"
        r = self.post(self.a, route, answers={str(i): "正确" for i in range(5)})
        self.assertEqual(r, self.post(self.a, route, answers={}))
        self.assertEqual(len(self.a.get("/api/v1/review").json()), 5)
        x = next(v for v in r["results"] if not v["correct"])
        alt = self.post(self.a, "v1/practice", mid=mid, retry=x["id"], variant=True)
        self.assertNotEqual(alt["questions"][0]["stem"], x["stem"])
        self.assertEqual(len(alt["questions"]), 1)
        with storage.sql() as c:
            answer = json.loads(
                c.execute(
                    "select questions from papers where id=?", (alt["id"],)
                ).fetchone()[0]
            )[0]["answer"]
        self.post(self.a, "v1/practice/" + alt["id"] + "/submit", answers={"0": answer})
        k = next(
            k
            for k in self.a.get("/api/v1/knowledge/" + mid).json()
            if k["id"] == x["kp"]
        )
        self.assertEqual((k["right"], k["total"]), (1, 2))

    def test_states(self):
        for log, expected in [
            ([None], "未学习"),
            ([True, False], "练习不足"),
            ([True] * 4 + [False], "待复习"),
            ([False] * 2 + [True] * 4, "逐步掌握"),
        ]:
            self.assertEqual(practice.mastery(log), expected)

    def test_mcp(self):
        mid = self.make(self.a)["id"]
        self.assertEqual(len(luxlink.run("tools/list", {})["tools"]), 8)
        token = self.post(self.a, "v1/link/grant", ids=[mid])["token"]

        def read(i):
            return self.b.post(
                "/api/v1/link/read",
                headers={"Authorization": "Bearer " + token},
                json={"name": "get_note", "arguments": {"id": i}},
            )

        self.assertEqual(read("demo").status_code, 403)
        r = read(mid)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("uid", r.json())
        self.post(self.a, "v1/link/revoke")
        self.assertEqual(read(mid).status_code, 401)

    def test_offline(self):
        path = "v1/materials/" + self.make(self.a)["id"] + "/organize"
        self.assertIn("本地", self.post(self.a, path, consent=True)["engine"])
        self.assertEqual(
            learning.checked(
                [dict(name="错", source="s3", quote="虚构")],
                learning.fetch(self.uid, "demo"),
            ),
            [],
        )
        with (
            patch.dict(os.environ, DEEPSEEK_KEY="fake"),
            patch("urllib.request.urlopen", side_effect=TimeoutError) as send,
        ):
            self.assertFalse(provider.ask("test", "data", True))
            self.assertEqual(send.call_count, 1)
            with storage.sql(True) as c:
                c.execute("update calls set fee=800000")
            self.assertFalse(provider.ask("test", "data", True))
            self.assertEqual(send.call_count, 1)
        with patch(
            "backend.learning.ask",
            return_value={
                "summary": "错",
                "points": [{"source": "s1", "quote": "虚构"}],
            },
        ):
            self.assertIn("本地", self.post(self.a, path, consent=True)["engine"])

    def test_import(self):
        for i in [0, 1]:
            legacy = storage._seed()
            legacy["users"] = {"A": {"points": 5, "owned": []}}
            if i:
                legacy["materials"] = [
                    {"uid": "A", "id": "legacy", "title": "旧资料", "content": "测试"}
                ]
            path = self.path / f"{i}.json"
            raw = storage.dump(legacy).encode()
            path.write_bytes(raw)
            with patch.object(storage, "DB", self.path / f"old{i}.db"):
                self.assertEqual(storage.migrate(path)["users"], [1, 1])
                self.assertTrue(storage.migrate(path)["alreadyImported"])
                self.assertEqual(raw, path.read_bytes())
