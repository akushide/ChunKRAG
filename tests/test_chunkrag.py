import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from chunkrag import config
from chunkrag.chunkers import atoms_of, chunk_fixed, chunk_heading, chunk_parent_child, flat_words
from chunkrag.normalize import ZWNJ, match_key, n_words, normalize
from chunkrag.parser import parse_markdown

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data")

SAMPLE = """<!-- table_000 -->
```json
{"headers": ["عنوان", "فهرست مطالب", "صفحه"], "rows": [["فصل اول:", "تعاریف", "۳"]]}
```

## مقدمه:
متن مقدمه سند.

# فصل اول- تعاریف

## ماده ۱-
تعاریف عبارتند از:

### ۱-۱- وزارت:
منظور وزارت علوم است.

### تبصره ۱ —
متن تبصره یک. جمله دوم تبصره.

### ماده ۲.
متن ماده دو که با سه علامت آمده است.

# «پیوست شماره چهار»

## دستورالعمل نحوه نگهداری اموال
## موضوع ماده «۶۳» آیین‌نامه مالی و معاملاتی

## ۱ — کلیات

## مادۀ ۱ —
متن ماده یک پیوست.

# ۲ — انتقالات

## ماده ۶ —
متن ماده شش مطابق جدول زیر:

<!-- table_001 -->
```json
{"table_id": "table_001", "headers": ["ردیف", "بازه"], "rows": [["۱", "کمتر از «۱۰۰»"], ["۲", "----"]]}
```
"""


class NormalizeTest(unittest.TestCase):
    def test_keeps_zwnj_and_correct_words(self):
        s = "استاد ممتازی و فوق‌العاده و آیین‌نامه"
        self.assertEqual(normalize(s), s)
        self.assertIn(ZWNJ, normalize("می‌شود"))

    def test_unifies_letters_digits_and_marks(self):
        self.assertEqual(normalize("مادۀ ۲۱ و مادهٔ ٢٢ كيف"), "ماده 21 و ماده 22 کیف")
        self.assertEqual(normalize("مـــاده‌ ‌دو"), "ماده دو")

    def test_match_key_ignores_zwnj(self):
        self.assertEqual(match_key("فوق‌العاده"), match_key("فوقالعاده"))


class ParserTest(unittest.TestCase):
    def setUp(self):
        self.doc = parse_markdown(SAMPLE, "T", "سند آزمایشی")
        self.by_uid = {a.uid.split("#")[0]: a for a in self.doc.articles}

    def test_articles_and_ids(self):
        self.assertEqual([a.uid.split("#")[0] for a in self.doc.articles if a.number],
                         ["T/F1/M1", "T/F1/M2", "T/P4/M1", "T/P4/M6"])

    def test_sub_regulations_keep_their_own_numbering(self):
        md = "# پیوست شماره هفت: پایه تشویقی\n\n## دستورالعمل بند الف\n\n## ماده ۱ —\nالف یک.\n\n## دستورالعمل بند ب\n\n## ماده ۱ —\nب یک.\n"
        doc = parse_markdown("# فصل اول: کلیات\n\n## ماده ۱ —\nمتن.\n\n" + md, "T", "سند")
        self.assertEqual([a.uid for a in doc.articles if a.number], ["T/F1/M1", "T/P7.1/M1", "T/P7.2/M1"])
        self.assertFalse([i for i in doc.issues if i["kind"] == "duplicate_article"])

    def test_toc_is_not_content(self):
        self.assertFalse(any("فهرست" in b.text for a in self.doc.articles for b in a.blocks))

    def test_irregular_headings(self):
        kinds = {i["kind"] for i in self.doc.issues}
        self.assertIn("article_level", kinds)        # ### ماده 2
        self.assertIn("h1_not_chapter", kinds)       # # 2 — انتقالات
        a = self.by_uid["T/P4/M6"]
        self.assertTrue(a.chapter.startswith("پیوست شماره چهار: دستورالعمل نحوه نگهداری اموال"))
        self.assertEqual(a.section, "2 — انتقالات")

    def test_subheadings_and_tables_stay_in_their_article(self):
        a = self.by_uid["T/F1/M1"]
        self.assertEqual([b.label for b in a.blocks], ["", "1-1- وزارت", "تبصره 1"])
        self.assertEqual(a.blocks[1].text, "1-1- وزارت: منظور وزارت علوم است.")
        t = self.by_uid["T/P4/M6"].blocks[-1]
        self.assertEqual(t.kind, "table")
        self.assertEqual(t.text.split("\n"), ["ردیف: 1 | بازه: کمتر از «100»", "ردیف: 2"])


def real_docs():
    for fname, (doc_id, title) in config.DOCS.items():
        path = os.path.join(DATA, fname)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                yield parse_markdown(f.read(), doc_id, title)


class ChunkInvariantTest(unittest.TestCase):
    """No strategy may lose or invent text. Run on the sample and on every real document present."""

    def docs(self):
        return [parse_markdown(SAMPLE, "T", "سند آزمایشی"), *real_docs()]

    def test_fixed_reconstructs_the_document(self):
        for doc in self.docs():
            words = [w for w, _ in flat_words(doc)]
            for size, overlap in [(50, 10), (200, 40)]:
                chunks = chunk_fixed(doc, size, overlap)
                rebuilt = []
                for c in chunks:
                    w = c["text"].split()
                    self.assertLessEqual(len(w), size)
                    rebuilt += w[len(rebuilt) - c["start_word"]:]
                self.assertEqual(rebuilt, words, doc.doc_id)

    def test_heading_and_parent_child_cover_every_atom(self):
        for doc in self.docs():
            heading = chunk_heading(doc, 350)
            parents, children = chunk_parent_child(doc, 600, 90, 20)
            pid = {p["id"]: p for p in parents}
            self.assertEqual(len({c["id"] for c in heading}), len(heading))
            self.assertEqual(len({c["id"] for c in children}), len(children))
            for name, recs in (("heading", heading), ("parent", parents), ("child", children)):
                by_art = {}
                for r in recs:
                    self.assertEqual(len(r["refs"]), 1)
                    by_art.setdefault(r["primary"], []).append(r["text"])
                for art in doc.articles:
                    texts = "\n".join(by_art.get(art.uid, []))
                    for atom in atoms_of(art, 90):
                        self.assertIn(atom.text, texts, f"{name} lost text of {art.uid}")
            for c in children:
                self.assertIn(c["parent_id"], pid)
                self.assertEqual(pid[c["parent_id"]]["primary"], c["primary"])
                body = c["text"].split("\n", 1)[1]
                self.assertLessEqual(n_words(body), 90 + 20 + 8, c["text"])   # +ctx line of a table continuation

    def test_size_limits(self):
        for doc in self.docs():
            for c in chunk_heading(doc, 350):
                body = c["text"].split("\n", 1)[1]
                self.assertLessEqual(n_words(body), int(350 * 1.2) + 8)


if __name__ == "__main__":
    unittest.main()


class TestRetrievalEval(unittest.TestCase):
    def test_bm25_ranks_matching_doc_first(self):
        from chunkrag.retrieval_eval import BM25
        bm = BM25(["سال مالی دانشگاه از فروردین شروع می‌شود", "نصاب معاملات جزئی", "مرخصی استحقاقی کارکنان"])
        self.assertEqual(bm.search("نصاب معاملات", 1), [1])

    def test_article_uid_strips_part(self):
        from chunkrag.retrieval_eval import art
        self.assertEqual(art("FM/X0/M0#2"), "FM/X0/M0")


class FakeEncoder:
    """Deterministic hashed bag-of-words vectors: lets the dense path run without torch."""
    name = "fake"

    def encode(self, texts):
        import numpy as np, zlib
        from chunkrag.retrieval_eval import tokens
        v = np.zeros((len(texts), 256), dtype=np.float32)
        for i, t in enumerate(texts):
            for tok in tokens(t.split(": ", 1)[-1]):
                v[i, zlib.crc32(tok.encode()) % 256] += 1
        n = np.linalg.norm(v, axis=1, keepdims=True)
        return v / np.where(n == 0, 1, n)


class TestDenseRetrieval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        from chunkrag import embed
        cls.tmp = tempfile.mkdtemp()
        cls.gold = os.path.join(ROOT, "gold", "gold_v1.json")
        embed.run(FakeEncoder(), os.path.join(ROOT, "out", "chunks"), cls.gold, cls.tmp)

    def test_resumable_skip(self):
        from chunkrag import embed
        mtime = os.path.getmtime(os.path.join(self.tmp, "heading.npy"))
        embed.run(FakeEncoder(), os.path.join(ROOT, "out", "chunks"), self.gold, self.tmp)
        self.assertEqual(mtime, os.path.getmtime(os.path.join(self.tmp, "heading.npy")))

    def test_dense_and_hybrid_find_obvious_article(self):
        import json
        from chunkrag.retrieval_eval import retrieve, art
        qs = [q for q in json.load(open(self.gold, encoding="utf-8")) if q["id"] == "Mali-Q08"]
        for retriever in ("e5", "hybrid"):
            for s in ("heading", "parent_child", "fixed_w200_o40"):
                res = retrieve(s, os.path.join(ROOT, "out", "chunks"), qs, 7, "question", retriever, self.tmp)
                self.assertEqual(len(res["Mali-Q08"]), 7)
                got = {art(r["uid"]) for c in res["Mali-Q08"] for r in c["refs"]}
                self.assertIn("Mali/F5/M42", got, (retriever, s))

    def test_rrf(self):
        from chunkrag.retrieval_eval import rrf
        self.assertEqual(rrf([[1, 2, 3], [2, 1, 4]], 2), [1, 2])
