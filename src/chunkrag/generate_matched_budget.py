"""Stage 2: answer generation for every (question, chunking strategy, k), resumable.

    set M19_DIR=C:/path/M19-RAG-Judge-Benchmark
    PYTHONPATH=src python -m chunkrag.generate --retrieval out/retrieval/e5_question_user.jsonl \
        --gold gold/gold_v2.json --keys-file Keys.env --out out/answers/e5_question_user.csv

Generation follows the M19 platform, script version 24 (`answer_question`): same model
(openai/gpt-oss-120b on Groq), temperature 0.2, context assembly (<= 10,500 characters),
output limits per depth (k=3 Instant 1000, k=5 Deep 1800, k=7 Deeper 2800 tokens), up to two
continuation calls with the same safe-merge rules, and the same citation stripping. These
helpers are executed from the pinned M19 file (see m19.py). The system prompt is the v24
prompt with two edits only: the domain sentence, and one sentence specific to building
inspection removed. The exact prompt and its sha256 are logged with every row.

Contexts are fixed in advance: each case uses the top-k chunks stored by retrieval_eval --dump
(or, for two_stage dumps, the final list stored per k in `chunks_by_k`).
Rows are appended to a CSV as soon as they are produced; rerunning the same command resumes.
Loop order is question -> strategy -> k, so a partial run holds complete blocks per question.
"""
import argparse
import ast
import csv
import hashlib
import json
import os
import time
from datetime import datetime, timezone

from . import m19
from .groq_pool import make_pool

MODEL = "openai/gpt-oss-120b"
K_DEPTH = {3: "Instant", 5: "Deep", 7: "Deeper"}
NOT_FOUND = "پاسخ در اطلاعات موجود یافت نشد."
UNFINISHED_NOTE = "⚠️ تکمیل پاسخ تأیید نشد"

M19_DOMAIN = "شما دستیار فنی مبحث نوزدهم مقررات ملی ساختمان ایران هستید. "
TVU_DOMAIN = ("شما دستیار پاسخ‌گویی به آیین‌نامه‌های مالی و معاملاتی و استخدامی اعضای هیئت علمی "
              "و غیر هیئت علمی دانشگاه ملی مهارت هستید. ")
M19_ONLY = "از نسبت دادن عدد مربوط به بازرسی ساختمان به آزمون صلاحیت افراد خودداری کنید. "

FIELDS = ["case_id", "qid", "bylaw", "field", "retriever", "strategy", "k", "depth", "question",
          "reference_answer", "qtype", "difficulty", "answer", "status", "finish_reason",
          "generation_calls", "continuation_calls", "answer_complete", "prompt_tokens",
          "completion_tokens", "total_tokens", "latency_s", "context_chars", "context_original_chars",
          "context_budget_tokens", "context_estimated_tokens", "context_truncated",
          "context_sha256", "context_original_sha256", "context_text", "chunk_ids",
          "chunk_refs", "model", "prompt_sha256", "m19_helpers_sha256", "key_slot", "created_utc"]


def v24_system_prompt(m19_path=None):
    """The `system` string of answer_question() in M19 script v24, adapted to the bylaws."""
    with open(os.path.join(m19.m19_dir(m19_path), m19.PLATFORM), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "answer_question")
    node = next(n for n in ast.walk(fn) if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "system" for t in n.targets))
    text = ast.literal_eval(node.value)
    for old in (M19_DOMAIN, M19_ONLY):
        if text.count(old) != 1:
            raise SystemExit("M19 v24 system prompt changed; check generate.py edits")
    return text.replace(M19_DOMAIN, TVU_DOMAIN).replace(M19_ONLY, "")


def user_content(question, context):
    return f"متن منابع:\n{context}\n\nپرسش کاربر:\n{question}"


def estimate_user_tokens(encoding, question, context):
    """Estimate context tokens only; question and message framing stay identical across strategies."""
    return len(encoding.encode(context, disallowed_special=()))


def context_sha256(context):
    """SHA-256 of the UTF-8 context text that was actually supplied to the model."""
    return hashlib.sha256(context.encode("utf-8")).hexdigest()


def truncate_user_content(encoding, question, context, target_tokens):
    """Keep the complete question and truncate only the context to an exact token prefix.

    Returns the complete user message, the exact context prefix sent to the model, its token
    count, and whether it was truncated. Keeping the context separate makes the generation
    record independently auditable even when truncation cuts through a chunk or a document tag.
    """
    ids = encoding.encode(context, disallowed_special=())
    if len(ids) <= target_tokens:
        return user_content(question, context), context, len(ids), False
    trimmed_context = encoding.decode(ids[:target_tokens])
    actual = len(encoding.encode(trimmed_context, disallowed_special=()))
    if actual != target_tokens:
        raise RuntimeError(
            f"Tokenizer round-trip produced {actual} context tokens, expected {target_tokens}; "
            "inspect tokenizer/version."
        )
    return user_content(question, trimmed_context), trimmed_context, actual, True


def matched_context_budgets(retrieval_path, gold_path, ks, field, helpers, encoding):
    """Per (question, k), choose the smallest context-token count across strategies."""
    gold = {q["id"]: q for q in json.load(open(gold_path, encoding="utf-8"))}
    counts = {}
    with open(retrieval_path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            q = gold.get(r["qid"])
            if q is None:
                continue
            for k in ks:
                chunks = r.get("chunks_by_k", {}).get(str(k)) or r["chunks"][:k]
                context = helpers["compose_context"](chunks, helpers["MAX_CONTEXT"])
                n = estimate_user_tokens(encoding, q[field], context)
                key = (r["qid"], k)
                counts[key] = min(counts.get(key, n), n)
    return counts


class Generator:
    """Port of M19 v24 answer_question(): only the Groq client and the prompt differ."""

    def __init__(self, client, helpers, system, model=MODEL, retry_wait=None, sleep=time.sleep, log=print):
        self.client, self.h, self.system, self.model = client, helpers, system, model
        self.retry_wait = retry_wait or (lambda e, k: min(120, 5 * 2 ** k))
        self.sleep, self.log = sleep, log

    def _call(self, messages, limit, retries=12):
        for k in range(retries):
            try:
                return self.client.chat.completions.create(
                    model=self.model, temperature=0.2, max_tokens=limit, timeout=120, messages=messages)
            except Exception as e:
                wait = self.retry_wait(e, k)
                self.log(f"  retry {k + 1}/{retries} in {wait:.0f}s: {type(e).__name__}: {str(e)[:140]}")
                self.sleep(wait)
        raise RuntimeError("generation failed after retries")

    def answer(self, question, chunks, depth, encoding=None, context_budget_tokens=None):
        h = self.h
        meta = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "finish_reason": "",
                "generation_calls": 0, "continuation_calls": 0, "answer_complete": True}
        if not chunks:
            meta["finish_reason"] = "no_sources"
            return NOT_FOUND, meta, 0
        context = h["compose_context"](chunks, h["MAX_CONTEXT"])
        full_user = user_content(question, context)
        context_sent = context
        context_truncated = False
        estimated_tokens = None
        if encoding is not None and context_budget_tokens is not None:
            user_msg, context_sent, estimated_tokens, context_truncated = truncate_user_content(
                encoding, question, context, context_budget_tokens)
            if estimated_tokens != context_budget_tokens:
                raise RuntimeError("Matched context token budget was not achieved")
        else:
            user_msg = full_user
        messages = [{"role": "system", "content": self.system},
                    {"role": "user", "content": user_msg}]
        answer, finish, complete = "", "unknown", False
        for attempt in range(3):
            limit = h["DEPTH_MAX_TOKENS"].get(depth, 1800) if attempt == 0 else 1200
            resp = self._call(messages, limit)
            meta["generation_calls"] += 1
            choice = resp.choices[0]
            part = (choice.message.content or "").strip()
            finish = getattr(choice, "finish_reason", None) or "unknown"
            usage = getattr(resp, "usage", None)
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                v = getattr(usage, key, None) if usage is not None else None
                meta[key] = None if (v is None or meta[key] is None) else meta[key] + int(v)
            if attempt == 0:
                answer = part
            else:
                merged, safe = h["_merge_continuation"](answer, part)
                if safe:
                    answer = merged
                else:
                    if attempt == 2:
                        complete = False
                        break
                    messages = [{"role": "system", "content": self.system},
                                {"role": "user", "content": user_msg + "\n\n"
                                 "پاسخ قبلی در میانه جمله قطع شد. پاسخ را از ابتدا به صورت یک متن کامل، "
                                 "منسجم و مختصر بازنویسی کن. متن قبلی را به پاسخ نچسبان. "
                                 "از تکرار فهرست‌ها و نتیجه‌گیری‌های اضافی پرهیز کن."}]
                    answer = ""
                    continue
            if finish != "length":
                complete = bool(answer) and not h["_looks_unfinished"](answer)
                break
            if attempt == 2 or not part:
                break
            meta["continuation_calls"] += 1
            messages.extend([{"role": "assistant", "content": answer},
                             {"role": "user", "content": "خروجی در میانه متن قطع شده است. فقط ادامه لازم را بنویس؛ "
                              "هیچ عنوان، جمله یا فهرستی را از ابتدا تکرار نکن. "
                              "ادامه را از مرز مناسب جمله یا بند آغاز کن و در اولین فرصت پاسخ را کامل پایان بده."}])
        if not complete:
            answer = (answer.rstrip() + "\n\n⚠️ تکمیل پاسخ تأیید نشد؛ ممکن است متن ناقص باشد.").strip()
        answer = h["clean_display_citations"](answer)
        meta["finish_reason"], meta["answer_complete"] = finish, complete
        meta["context_estimated_tokens"] = estimated_tokens
        meta["context_truncated"] = context_truncated
        meta["context_text"] = context_sent
        meta["context_sha256"] = context_sha256(context_sent)
        meta["context_original_chars"] = len(context)
        meta["context_original_sha256"] = context_sha256(context)
        return answer or NOT_FOUND, meta, len(context_sent)


def status_of(answer, complete):
    if "پاسخ در اطلاعات موجود یافت نشد" in answer:
        return "not_found"
    return "success" if complete else "truncated"


def load_cases(retrieval_path, gold_path, ks, strategies=None, qids=None):
    gold = {q["id"]: q for q in json.load(open(gold_path, encoding="utf-8"))}
    by_q = {}
    with open(retrieval_path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if strategies and r["strategy"] not in strategies:
                continue
            by_q.setdefault(r["qid"], []).append(r)
    order = [q for q in gold if q in by_q and (not qids or q in qids)]
    for qid in order:
        for r in by_q[qid]:
            for k in ks:
                yield gold[qid], r, k


def done_ids(path):
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {row["case_id"] for row in csv.DictReader(f)}


def append(path, row):
    new = not os.path.exists(path)
    if not new:
        with open(path, encoding="utf-8-sig", newline="") as f:
            existing_fields = next(csv.reader(f), [])
        if existing_fields != FIELDS:
            raise SystemExit(
                f"{path} uses a legacy output schema without exact-context provenance. "
                "Choose a new --out path; do not append provenance-aware rows to it."
            )
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def run(a, client=None, sleep=time.sleep, log=print):
    helpers, helpers_sha = m19.platform_helpers(a.m19)
    system = v24_system_prompt(a.m19)
    psha = m19.sha256_text(system)
    adv = m19.load_module(a.m19, m19.ADV_JUDGES, "m19_adv_for_retry")
    pool = client or make_pool(a.keys_file, log=log)
    gen = Generator(pool, helpers, system, a.model, adv._retry_wait, sleep, log)
    done = done_ids(a.out)
    ks = [int(k) for k in a.ks.split(",")]
    encoding = None
    budgets = {}
    if a.matched_context_budget:
        try:
            import tiktoken
        except ImportError as e:
            raise SystemExit("Matched-token mode requires tiktoken. Install it with: python -m pip install tiktoken") from e
        try:
            encoding = tiktoken.get_encoding(a.context_tokenizer)
        except Exception as e:
            raise SystemExit(f"Cannot load tiktoken encoding {a.context_tokenizer!r}: {e}") from e
        budgets = matched_context_budgets(a.retrieval, a.gold, ks, a.field, helpers, encoding)
    strategies = a.strategies.split(",") if a.strategies else None
    qids = set(a.qids.split(",")) if a.qids else None
    same = {}
    if getattr(a, "skip_same_as", None):
        with open(a.skip_same_as, encoding="utf-8") as f:
            for line in f:
                o = json.loads(line)
                for kk, v in o.get("chunks_by_k", {}).items():
                    same[(o["qid"], o["strategy"], kk)] = [c["id"] for c in v]
    n_new = 0
    for q, r, k in load_cases(a.retrieval, a.gold, ks, strategies, qids):
        case_id = f"{r['retriever']}|{r['field']}|{r['strategy']}|k{k}|{q['id']}"
        if case_id in done:
            continue
        if a.limit and n_new >= a.limit:
            break
        chunks = r.get("chunks_by_k", {}).get(str(k)) or r["chunks"][:k]
        if getattr(a, "changed_only", False) and not r.get("two_stage", {}).get(str(k), {}).get("changed", True):
            continue
        if same.get((q["id"], r["strategy"], str(k))) == [c["id"] for c in chunks]:
            continue   # identical context in an earlier two-stage version: its answer is reused
        t0 = time.time()
        depth = a.fixed_depth or K_DEPTH[k]
        budget = budgets.get((q["id"], k)) if a.matched_context_budget else None
        ans, meta, ctx_len = gen.answer(q[r["field"]], chunks, depth, encoding, budget)
        append(a.out, {
            "case_id": case_id, "qid": q["id"], "bylaw": q["bylaw"], "field": r["field"],
            "retriever": r["retriever"], "strategy": r["strategy"], "k": k, "depth": depth,
            "question": q[r["field"]], "reference_answer": q["answer"], "qtype": q["type"],
            "difficulty": q["difficulty"], "answer": ans,
            "status": status_of(ans, meta["answer_complete"]), **meta,
            "latency_s": round(time.time() - t0, 2), "context_chars": ctx_len,
            "context_budget_tokens": budget if budget is not None else "",
            "context_estimated_tokens": meta.get("context_estimated_tokens") if meta.get("context_estimated_tokens") is not None else "",
            "context_truncated": meta.get("context_truncated", ""),
            "chunk_ids": json.dumps([c["id"] for c in chunks], ensure_ascii=False),
            "chunk_refs": json.dumps(sorted({u for c in chunks for u in c["refs"]}), ensure_ascii=False),
            "model": a.model, "prompt_sha256": psha, "m19_helpers_sha256": helpers_sha,
            "key_slot": getattr(pool, "current", ""), "created_utc": datetime.now(timezone.utc).isoformat()})
        n_new += 1
        log(f"{case_id}: {meta['finish_reason']} {meta['total_tokens']} tok")
        if a.delay:
            sleep(a.delay)
    log(f"done: {n_new} new rows -> {a.out}")
    return n_new


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--retrieval", help="jsonl from retrieval_eval --dump")
    ap.add_argument("--gold", default="gold/gold_v2.json")
    ap.add_argument("--out")
    ap.add_argument("--m19", default=None, help="local clone of M19-RAG-Judge-Benchmark (or env M19_DIR)")
    ap.add_argument("--keys-file", default="Keys.env")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--ks", default="3,5,7")
    ap.add_argument("--strategies", default="", help="comma list; default all")
    ap.add_argument("--qids", default="", help="comma list of question ids; default all")
    ap.add_argument("--limit", type=int, default=0, help="stop after N new rows (trial runs)")
    ap.add_argument("--changed-only", action="store_true",
                    help="two-stage dumps: generate only cases whose context differs from stage 1")
    ap.add_argument("--skip-same-as", default=None,
                    help="another two-stage dump: skip cases whose final context is identical there")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between cases")
    ap.add_argument("--field", default="question_user", help="question field in gold data")
    ap.add_argument("--fixed-depth", choices=("Instant", "Deep", "Deeper"), default=None,
                    help="use one generation depth for every k")
    ap.add_argument("--matched-context-budget", action="store_true",
                    help="match estimated context-token counts across strategies per question and k")
    ap.add_argument("--context-tokenizer", default="o200k_base",
                    help="tiktoken encoding used for preflight matching (default: o200k_base)")
    ap.add_argument("--show-prompt", action="store_true", help="print the adapted system prompt and exit")
    a = ap.parse_args(argv)
    if a.show_prompt:
        print(v24_system_prompt(a.m19))
        return
    if not a.retrieval or not a.out:
        ap.error("--retrieval and --out are required")
    run(a)


if __name__ == "__main__":
    main()
