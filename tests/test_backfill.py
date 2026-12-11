import csv, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import backfill_exact_context as B
from chunkrag.generate_matched_budget import context_sha256, FIELDS


class FakeEnc:                       # one token per 3 characters, exactly invertible
    def encode(self, s, disallowed_special=()):
        return [s[i:i + 3] for i in range(0, len(s), 3)]
    def decode(self, ids):
        return "".join(ids)


def compose(chunks, max_chars):
    out, total = "", 0
    for i, c in enumerate(chunks, 1):
        b = f"<سند شماره={i}>\n{c['text']}\n</سند>\n"
        if total + len(b) > max_chars:
            out += b[:max_chars - total]
            break
        out += b; total += len(b)
    return out


H = {"compose_context": compose, "MAX_CONTEXT": 10500}
CH = [{"id": "a", "text": "الف" * 40}, {"id": "b", "text": "ب" * 90}, {"id": "c", "text": "ج" * 20}]


def legacy_row(budget, truncated=None):
    enc = FakeEnc()
    ctx = compose(CH, 10500)
    n = len(enc.encode(ctx))
    trunc = n > budget
    return {f: "" for f in FIELDS} | {
        "case_id": "x|q|pc_parent|k3|Q1", "qid": "Q1", "strategy": "pc_parent", "k": "3",
        "question": "پرسش", "chunk_ids": json.dumps(["a", "b", "c"]),
        "context_chars": str(len(ctx)), "context_budget_tokens": str(min(budget, n)),
        "context_estimated_tokens": str(min(budget, n)),
        "context_truncated": str(trunc if truncated is None else truncated)}


REC = {("Q1", "pc_parent"): {"chunks_by_k": {"3": CH}, "chunks": CH}}


def test_truncated_row_replays_and_verifies():
    out, bad = B.backfill([legacy_row(40)], REC, H, FakeEnc())
    assert not bad and len(out) == 1
    r = out[0]
    assert r["context_truncated"] is True and r["context_estimated_tokens"] == 40
    assert len(r["context_text"]) == r["context_chars"] < r["context_original_chars"]
    assert context_sha256(r["context_text"]) == r["context_sha256"]
    assert r["context_provenance"] == B.PROVENANCE


def test_untruncated_row_keeps_full_context():
    out, bad = B.backfill([legacy_row(10 ** 6)], REC, H, FakeEnc())
    assert not bad and out[0]["context_truncated"] is False
    assert out[0]["context_sha256"] == out[0]["context_original_sha256"]


def test_mismatch_is_reported_and_row_skipped():
    row = legacy_row(40); row["context_estimated_tokens"] = "41"
    out, bad = B.backfill([row], REC, H, FakeEnc())
    assert not out and "replayed tokens" in bad[0][1]
    wrong = legacy_row(40, truncated=False)
    out, bad = B.backfill([wrong], REC, H, FakeEnc())
    assert not out and "truncation flag" in bad[0][1]


def test_changed_chunk_ids_detected():
    row = legacy_row(40); row["chunk_ids"] = json.dumps(["a", "b", "z"])
    out, bad = B.backfill([row], REC, H, FakeEnc())
    assert not out and "chunk_ids" in bad[0][1]
