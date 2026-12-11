"""Stage 2/3 tests with a fake Groq client. They need a local M19 clone: set M19_DIR."""
import csv
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
M19 = os.environ.get("M19_DIR", "")


def resp(text, finish="stop"):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish)],
                           usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15))


class RateLimitError(Exception):
    pass


class FakeClient:
    def __init__(self, script):
        self.script, self.seen = list(script), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.seen.append(kw)
        item = self.script.pop(0) if self.script else resp("پاسخ آزمایشی.")
        if isinstance(item, Exception):
            raise item
        return item


@unittest.skipUnless(os.path.isdir(M19), "set M19_DIR to a clone of M19-RAG-Judge-Benchmark")
class TestPipeline(unittest.TestCase):
    def setUp(self):
        from chunkrag.retrieval_eval import retrieve, dump
        self.tmp = tempfile.mkdtemp()
        self.dump = os.path.join(self.tmp, "ret.jsonl")
        gold = json.load(open(os.path.join(ROOT, "gold", "gold_v1.json"), encoding="utf-8"))
        self.qs = [q for q in gold if q["id"] in ("Mali-Q08", "FM-Q38")]
        for s in ("heading", "parent_child"):
            dump(self.dump, s, "question_user", "bm25",
                 retrieve(s, os.path.join(ROOT, "out", "chunks"), self.qs, 7, "question_user", "bm25"))

    def args(self, **kw):
        base = dict(retrieval=self.dump, gold=os.path.join(ROOT, "gold", "gold_v1.json"),
                    out=os.path.join(self.tmp, "ans.csv"), m19=M19, keys_file="", model="openai/gpt-oss-120b",
                    ks="3,5,7", strategies="", qids="Mali-Q08,FM-Q38", limit=0, delay=0)
        base.update(kw)
        return SimpleNamespace(**base)

    def test_prompt_adapted(self):
        from chunkrag.generate import v24_system_prompt
        p = v24_system_prompt(M19)
        self.assertIn("دانشگاه ملی مهارت", p)
        self.assertNotIn("مبحث نوزدهم", p)
        self.assertNotIn("بازرسی ساختمان", p)
        self.assertIn("پاسخ در اطلاعات موجود یافت نشد", p)

    def test_generate_resume_and_depth(self):
        from chunkrag.generate import run
        fake = FakeClient([])
        n = run(self.args(), client=fake, sleep=lambda s: None, log=lambda *x: None)
        self.assertEqual(n, 2 * 2 * 3)
        self.assertEqual(sorted({c["max_tokens"] for c in fake.seen}), [1000, 1800, 2800])
        self.assertEqual(run(self.args(), client=fake, sleep=lambda s: None, log=lambda *x: None), 0)
        rows = list(csv.DictReader(open(os.path.join(self.tmp, "ans.csv"), encoding="utf-8-sig")))
        self.assertEqual(len(rows), 12)
        k3 = [r for r in rows if r["k"] == "3"][0]
        self.assertEqual(len(json.loads(k3["chunk_ids"])), 3)

    def test_continuation_and_not_found(self):
        from chunkrag.generate import run
        fake = FakeClient([resp("بخش اول پاسخ است.", "length"), resp("بخش دوم پاسخ.", "stop"),
                           resp("پاسخ در اطلاعات موجود یافت نشد.")])
        run(self.args(ks="3", strategies="heading"), client=fake, sleep=lambda s: None, log=lambda *x: None)
        rows = list(csv.DictReader(open(os.path.join(self.tmp, "ans.csv"), encoding="utf-8-sig")))
        self.assertEqual(rows[0]["continuation_calls"], "1")
        self.assertIn("بخش دوم", rows[0]["answer"])
        self.assertEqual(rows[1]["status"], "not_found")

    def test_key_rotation(self):
        from chunkrag.groq_pool import KeyPool
        a = FakeClient([RateLimitError("Error code: 429 rate limit")])
        b = FakeClient([resp("ok")])
        clients = iter([a, b])
        pool = KeyPool(["k1", "k2"], make_client=lambda k: next(clients), log=lambda *x: None)
        self.assertEqual(pool.chat.completions.create(model="m").choices[0].message.content, "ok")
        self.assertEqual(pool.current, 2)

    def test_read_keys(self):
        from chunkrag.groq_pool import read_keys
        p = os.path.join(self.tmp, "Keys.env")
        open(p, "w").write("GROQ_API_KEY=aaa\nGROQ_API_KEY_3=ccc\nGROQ_API_KEY_2='bbb'\n")
        old = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("GROQ_API_KEY")}
        try:
            self.assertEqual(read_keys(p), ["aaa", "bbb", "ccc"])
        finally:
            os.environ.update(old)

    def test_judge_prepare_numeric_llm(self):
        from chunkrag import generate, judge
        generate.run(self.args(ks="5", strategies="heading"), client=FakeClient(
            [resp("سقف ۴٬۲۳۰٬۰۰۰٬۰۰۰ ریال است."), resp("پاسخ در اطلاعات موجود یافت نشد.")]),
            sleep=lambda s: None, log=lambda *x: None)
        pre = os.path.join(self.tmp, "j")
        judge.main(["--m19", M19, "prepare", "--answers", os.path.join(self.tmp, "ans.csv"),
                    "--retrieval", self.dump, "--gold", os.path.join(ROOT, "gold", "gold_v2.json"),
                    "--out", pre])
        inp = list(csv.DictReader(open(pre + "_input.csv", encoding="utf-8-sig")))
        ev = list(csv.DictReader(open(pre + "_evidence.csv", encoding="utf-8-sig")))
        ans = list(csv.DictReader(open(os.path.join(self.tmp, "ans.csv"), encoding="utf-8-sig")))
        gold2 = {q["id"]: q for q in json.load(open(os.path.join(ROOT, "gold", "gold_v2.json"), encoding="utf-8"))}
        for i, a in zip(inp, ans):
            self.assertEqual(i["reference_answer"], gold2[a["qid"]]["answer"])
        for e, a in zip(ev, ans):   # evidence is exactly the chunks the answer was generated from
            self.assertEqual([c["id"] for c in json.loads(e["retrieval_json"])], json.loads(a["chunk_ids"]))
        judge.main(["--m19", M19, "numeric", "--prefix", pre])
        num = list(csv.DictReader(open(pre + "_numeric.csv", encoding="utf-8-sig")))
        self.assertEqual(num[1]["answer_status"], "not_found")
        verdict = resp(json.dumps({"verdict": "correct", "score": 90, "error_type": "none", "reason": "-"}))
        judge.make_pool = lambda _f: FakeClient([verdict] * 10)
        judge.main(["--m19", M19, "llm", "--prefix", pre, "--delay", "0"])
        out = list(csv.DictReader(open(pre + "_llm.csv", encoding="utf-8-sig")))
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0]["llm_ref_verdict"], "correct")
        self.assertIn("tvu-domain", out[0]["prompt_version"])


class TestJudgeEvidence(unittest.TestCase):
    def test_visible_chunks_match_compose_context(self):
        from chunkrag.judge import visible_chunks, windows
        def compose(chunks, max_chars):  # the platform's rule, as extracted from M19 v24
            blocks, total = [], 0
            for i, ch in enumerate(chunks, 1):
                block = f'<سند شماره={i}>\n{ch["text"]}\n</سند>\n'
                if total + len(block) > max_chars:
                    remaining = max_chars - total
                    if remaining > 150:
                        blocks.append(block[:remaining])
                    break
                blocks.append(block)
                total += len(block)
            return blocks
        chunks = [{"id": str(i), "text": "ک" * n} for i, n in enumerate([400, 900, 700, 300])]
        for cap in (500, 1000, 1500, 2600, 5000):
            seen = visible_chunks(chunks, None, cap)
            blocks = compose(chunks, cap)
            self.assertEqual(len(seen), len(blocks))
            for s, b in zip(seen, blocks):
                self.assertIn(s["text"], b)
                self.assertEqual(len(b) - len(s["text"]), len(f'<سند شماره={1 + seen.index(s)}>\n')
                                 + (len("\n</سند>\n") if b.endswith("</سند>\n") else 0))
        text = "".join(chr(0x600 + i % 50) for i in range(2500))
        w = windows(text)
        self.assertTrue(all(len(x) <= 1000 for x in w))
        self.assertTrue(w[-1].endswith(text[-200:]))
        self.assertEqual(windows("کوتاه"), ["کوتاه"])


class TestJsonFallback(unittest.TestCase):
    def test_retries_once_without_json_mode(self):
        from chunkrag.judge import json_fallback
        calls = []
        def create(**kw):
            calls.append(kw)
            if "response_format" in kw:
                raise RuntimeError("Error code: 400 - Failed to validate JSON. Please adjust your prompt.")
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"a": 1}'))])
        log = os.path.join(tempfile.mkdtemp(), "fb.log")
        f = json_fallback(create, log)
        out = f(model="m", max_tokens=2500, response_format={"type": "json_object"},
                messages=[{"role": "user", "content": "پرسش"}])
        self.assertEqual(out.choices[0].message.content, '{"a": 1}')
        self.assertEqual(len(calls), 2)
        self.assertNotIn("response_format", calls[1])
        self.assertEqual(calls[1]["max_tokens"], 6000)
        calls.clear()
        def gen(**kw):
            calls.append(kw)
            if "response_format" in kw:
                raise RuntimeError("Error code: 400 - Failed to generate JSON. Please adjust your prompt.")
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
                content='<think>{x}</think>\n{"verdict": "correct"}'))])
        r = json_fallback(gen, log)(model="m", response_format={"type": "json_object"}, messages=[])
        self.assertEqual(r.choices[0].message.content, '{"verdict": "correct"}')
        def prose(**kw):
            if "response_format" in kw:
                raise RuntimeError("Error code: 400 - Failed to generate JSON.")
            return SimpleNamespace(choices=[SimpleNamespace(finish_reason="length",
                                   message=SimpleNamespace(content="<think>بی‌پایان..."))])
        r = json_fallback(prose, log)(model="m", response_format={"type": "json_object"}, messages=[])
        self.assertEqual(json.loads(r.choices[0].message.content)["verdict"], "judge_error")
        def rate(**kw):
            raise RuntimeError("429 rate limit")
        with self.assertRaises(RuntimeError):
            json_fallback(rate, log)(model="m")


class TestMatchedBudgetProvenance(unittest.TestCase):
    class CharEncoding:
        def encode(self, text, disallowed_special=()):
            return [ord(ch) for ch in text]

        def decode(self, ids):
            return "".join(chr(i) for i in ids)

    def test_generator_records_exact_truncated_context(self):
        from chunkrag.generate_matched_budget import Generator, context_sha256, user_content
        helpers = {
            "compose_context": lambda chunks, _max_chars: chunks[0]["text"],
            "MAX_CONTEXT": 10_500,
            "DEPTH_MAX_TOKENS": {"Deep": 100},
            "_merge_continuation": lambda answer, part: (answer + part, True),
            "_looks_unfinished": lambda answer: False,
            "clean_display_citations": lambda answer: answer,
        }
        client = FakeClient([resp("پاسخ آزمایشی.")])
        answer, meta, context_chars = Generator(client, helpers, "system").answer(
            "سوال", [{"id": "c1", "text": "abcdef"}], "Deep", self.CharEncoding(), 4)
        self.assertEqual(answer, "پاسخ آزمایشی.")
        self.assertEqual(meta["context_text"], "abcd")
        self.assertEqual(meta["context_sha256"], context_sha256("abcd"))
        self.assertEqual(meta["context_original_sha256"], context_sha256("abcdef"))
        self.assertEqual(meta["context_original_chars"], 6)
        self.assertTrue(meta["context_truncated"])
        self.assertEqual(context_chars, 4)
        self.assertEqual(client.seen[0]["messages"][1]["content"], user_content("سوال", "abcd"))

    def test_prepare_uses_saved_context_without_retrieval_reconstruction(self):
        from chunkrag import judge
        tmp = tempfile.mkdtemp()
        answers = os.path.join(tmp, "answers.csv")
        retrieval = os.path.join(tmp, "retrieval.jsonl")
        out = os.path.join(tmp, "judge")
        context = "<سند شماره=1>\nمتن بریده‌شده\n</سند>\n"
        with open(answers, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["case_id", "qid", "question", "reference_answer", "answer",
                                               "status", "context_chars", "context_sha256", "context_text",
                                               "chunk_ids"])
            w.writeheader()
            w.writerow({"case_id": "case-1", "qid": "Q1", "question": "پرسش", "reference_answer": "مرجع",
                        "answer": "پاسخ", "status": "success", "context_chars": len(context),
                        "context_sha256": judge.context_sha256(context), "context_text": context,
                        "chunk_ids": json.dumps(["missing-on-purpose"])})
        open(retrieval, "w", encoding="utf-8").close()
        old_helpers = judge.m19.platform_helpers
        judge.m19.platform_helpers = lambda _path: ({"compose_context": lambda chunks, max_chars: "", "MAX_CONTEXT": 10_500}, "unused")
        try:
            judge.prepare(SimpleNamespace(m19=None, retrieval=[retrieval], gold="", answers=answers, out=out))
        finally:
            judge.m19.platform_helpers = old_helpers
        with open(out + "_evidence.csv", encoding="utf-8-sig", newline="") as f:
            evidence = list(csv.DictReader(f))
        self.assertEqual(json.loads(evidence[0]["retrieval_json"])[0]["text"], context)

    def test_append_rejects_legacy_schema(self):
        from chunkrag.generate_matched_budget import append
        path = os.path.join(tempfile.mkdtemp(), "legacy.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(["case_id", "context_chars"])
        with self.assertRaises(SystemExit) as raised:
            append(path, {})
        self.assertIn("legacy output schema", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
