import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np  # noqa: E402

from chunkrag import assistant as A  # noqa: E402


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


class Fixture(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        ch, em = os.path.join(self.d, "chunks"), os.path.join(self.d, "emb")
        os.makedirs(ch)
        os.makedirs(em)
        parents = [
            {"id": "p1", "doc_id": "FM", "primary": "FM/F10/M105", "parts": 1, "part": 1, "article": "ماده 105",
             "text": "[آیین‌نامه | ماده 105]\nکمک‌هزینه به‌میزان بیست درصد نصاب معاملات کوچک مصوب هیئت‌وزیران", "refs": []},
            {"id": "p2", "doc_id": "FM", "primary": "FM/F2/M2", "parts": 1, "part": 1, "article": "ماده 2", "text": "[x]\nمتن", "refs": []},
            {"id": "p3", "doc_id": "Nesab1405", "primary": "Nesab1405/X0/M1", "parts": 1, "part": 1, "article": "ماده 1",
             "text": "[x]\nمعاملات کوچک تا ۴٬۲۳۰٬۰۰۰٬۰۰۰ ریال", "refs": []}]
        children = [{"id": f"c{i}", "doc_id": p["doc_id"], "parent_id": p["id"], "text": p["text"]}
                    for i, p in enumerate(parents)]
        write_jsonl(os.path.join(ch, "pc_parents.jsonl"), parents)
        write_jsonl(os.path.join(ch, "pc_children.jsonl"), children)
        vecs = np.array([[1, 0, 0], [0.6, 0.8, 0], [0, 0, 1]], dtype=np.float32)
        np.save(os.path.join(em, "pc_children.npy"), vecs)
        json.dump([c["id"] for c in children], open(os.path.join(em, "pc_children.ids.json"), "w"))
        self.index = A.Index(ch, em, lambda q: np.array([0.9, 0.43, 0.1], dtype=np.float32))
        self.articles = {"FM/F10/M105": {"chapter": "فصل دهم", "article": "ماده 105"},
                         "Nesab1405/X0/M1": {"chapter": "", "article": "ماده 1"}}


class TestIndex(Fixture):
    def test_second_stage_adds_referenced_decree_and_keeps_anchor(self):
        final, added = self.index.search("کمک‌هزینهٔ ازدواج چقدر است؟", 2)
        self.assertEqual([c["id"] for c in final], ["p1", "p3"])     # p2 replaced, anchor p1 kept
        self.assertEqual(added, ["Nesab1405"])

    def test_domain_filter_still_adds_referenced_decree(self):
        final, added = self.index.search("کمک‌هزینهٔ ازدواج", 2, docs={"FM"})
        self.assertEqual([c["id"] for c in final], ["p1", "p3"])
        self.assertEqual(added, ["Nesab1405"])
        final, added = self.index.search("کمک‌هزینهٔ ازدواج", 2, docs={"FM"}, second_stage=False)
        self.assertEqual([c["id"] for c in final], ["p1", "p2"])

    def test_prefix_stripped(self):
        self.assertEqual(A.PREFIX.sub("", "• 👤 👤 آیا کارپرداز؟"), "آیا کارپرداز؟")

    def test_source_label(self):
        p = self.index.parents["p1"]
        self.assertEqual(A.source_label(p, self.articles), "آیین‌نامهٔ استخدامی هیئت علمی — ماده ۱۰۵")


class FakeEngine:
    mode = "test"

    def __init__(self, index):
        self.index = index

    def ask(self, q, k, depth, domain):
        chunks, added = self.index.search(q, k, A.DOMAINS[domain][1])
        return "پاسخ آزمایشی", chunks, added, 10, None


class TestApp(Fixture):
    def test_http_roundtrip_and_log(self):
        log = os.path.join(self.d, "log.jsonl")
        app = A.App(FakeEngine(self.index), self.articles, log)
        srv = A.ThreadingHTTPServer(("127.0.0.1", 0), A.make_handler(app))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        self.assertIn("دستیار هوشمند", urllib.request.urlopen(url + "/?ask=x").read().decode("utf-8"))
        req = urllib.request.Request(url + "/api/ask", json.dumps({"question": "کمک‌هزینهٔ ازدواج", "depth": "instant"}).encode(),
                                     {"Content-Type": "application/json"})
        r = json.loads(urllib.request.urlopen(req).read())
        self.assertEqual((r["k"], r["depth_fa"]), (3, "فوری"))
        self.assertEqual(len(r["sources"]), 3)
        fb = urllib.request.Request(url + "/api/feedback", json.dumps({"id": r["id"], "stars": 5}).encode(),
                                    {"Content-Type": "application/json"})
        urllib.request.urlopen(fb).read()
        srv.shutdown()
        kinds = [json.loads(l)["type"] for l in open(log, encoding="utf-8")]
        self.assertEqual(kinds, ["answer", "feedback"])


if __name__ == "__main__":
    unittest.main()
