"""Stage 3: judging generated answers with the validated M19 judges (read-only reuse).

    PYTHONPATH=src python -m chunkrag.judge prepare --answers out/answers/e5_question_user.csv \
        --retrieval out/retrieval/e5_question_user.jsonl --gold gold/gold_v2.json \
        --out out/judge/e5_question_user
    PYTHONPATH=src python -m chunkrag.judge numeric --prefix out/judge/e5_question_user
    PYTHONPATH=src python -m chunkrag.judge llm --prefix out/judge/e5_question_user --keys-file Keys.env
    PYTHONPATH=src python -m chunkrag.judge llm --prefix out/judge/e5_question_user --keys-file Keys.env \
        --model qwen/qwen3-32b --tag qwen          # second, independent judge family
    PYTHONPATH=src python -m chunkrag.judge nli --prefix out/judge/e5_question_user \
        --nli-model C:/models/mdeberta-xnli

prepare  writes <prefix>_input.csv (case_id, benchmark_id, question, reference_answer, answer) and
         <prefix>_evidence.csv (the case's own top-k chunks), the formats M19_Advanced_Judges reads.
         benchmark_id = case_id, so each answer is judged against the context it was generated from.
numeric  numeric-consistency flag of the M19 v3 judge (reference numbers vs answer numbers), no model.
llm      M19 LLM judge (reference-based and evidence-only), prompt adv-judges-v1 with the domain
         sentence adapted; several Groq keys rotate on rate limits; resumable.
nli      M19 bidirectional NLI judge (mDeBERTa-v3-base-mnli-xnli); resumable.
"""
import argparse
import csv
import hashlib
import json
import re
import time
import os
from types import SimpleNamespace

from . import m19
from .groq_pool import make_pool


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


NLI_WINDOW, NLI_STRIDE = 1000, 800   # characters; M19's NLI judge keeps only 1500 chars / 512 tokens


def visible_chunks(chunks, compose, max_chars):
    """The part of each chunk the generator actually saw: the platform's compose_context keeps whole
    <سند> blocks up to max_chars and cuts the last one. Returns [{id, text}] in the same order."""
    out, total = [], 0
    for i, c in enumerate(chunks, 1):
        head, tail = f"<سند شماره={i}>\n", "\n</سند>\n"
        block = head + c["text"] + tail
        if total + len(block) > max_chars:
            remaining = max_chars - total
            if remaining > 150:
                out.append({"id": c["id"], "text": block[:remaining][len(head):]})
            break
        out.append(c)
        total += len(block)
    return out


def windows(text, size=NLI_WINDOW, stride=NLI_STRIDE):
    if len(text) <= size:
        return [text]
    return [text[i:i + size] for i in range(0, max(len(text) - size + stride, 1), stride)]


def context_sha256(context):
    return hashlib.sha256(context.encode("utf-8")).hexdigest()


def prepare(a):
    """Evidence = the exact chunks each answer was generated from (its chunk_ids column), looked up in
    one or more retrieval dumps, so a later re-run of retrieval cannot shift the evidence. With --gold
    the reference answer is taken from that gold version (e.g. gold_v2) instead of the copy frozen
    into the answers CSV at generation time.

    Two evidence files are written. For provenance-aware answer CSVs, their saved `context_text`
    is hash-checked and is authoritative; this preserves an exact token-truncated context. Legacy
    CSVs fall back to reconstructing the context from their chunk ids and retrieval dumps.
    `_evidence.csv` holds the text for the LLM evidence judge, while `_evidence_nli.csv` holds
    overlapping 1,000-character windows because the NLI model reads at most 512 tokens and M19
    otherwise keeps only the first 1,500 characters of a chunk. Without windowing, evidence
    scores would penalise long chunks (400-word windows, parents), which is the comparison under
    test.
    """
    helpers, _ = m19.platform_helpers(a.m19)
    compose, max_ctx = helpers["compose_context"], helpers["MAX_CONTEXT"]
    texts = {}
    for path in a.retrieval:
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                for c in r["chunks"] + [c for v in r.get("chunks_by_k", {}).values() for c in v]:
                    texts[c["id"]] = c["text"]
    gold = {}
    if a.gold:
        gold = {q["id"]: q for q in json.load(open(a.gold, encoding="utf-8"))}
    rows, ev, ev_nli, changed, bad_ctx = [], [], [], set(), []
    exact_contexts, legacy_truncated = 0, []
    for r in read_csv(a.answers):
        ref = r["reference_answer"]
        if gold:
            ref = gold[r["qid"]]["answer"]
            if ref != r["reference_answer"]:
                changed.add(r["qid"])
        rows.append({"case_id": r["case_id"], "benchmark_id": r["case_id"], "question": r["question"],
                     "reference_answer": ref, "answer": r["answer"], "gen_status": r["status"]})

        # Matched-budget generation records the precise (possibly mid-chunk) context sent to the
        # model. A non-empty SHA-256 marks it as authoritative and makes retrieval reconstruction
        # unnecessary; this also permits judging after a retrieval dump has been archived.
        saved_hash = r.get("context_sha256", "")
        if saved_hash:
            context = r.get("context_text", "")
            if context_sha256(context) != saved_hash:
                raise SystemExit(f"{r['case_id']}: saved context_sha256 does not match context_text")
            if len(context) != int(r.get("context_chars") or 0):
                bad_ctx.append(r["case_id"])
            seen = [{"id": f"{r['case_id']}~exact_context", "text": context}]
            exact_contexts += 1
        else:
            ids = json.loads(r["chunk_ids"])
            missing = [i for i in ids if i not in texts]
            if missing:
                raise SystemExit(f"{r['case_id']}: chunk ids not in the retrieval dumps: {missing}")
            chunks = [{"id": i, "text": texts[i]} for i in ids]
            if len(compose(chunks, max_ctx)) != int(r["context_chars"]):
                bad_ctx.append(r["case_id"])
            seen = visible_chunks(chunks, compose, max_ctx)
            if str(r.get("context_truncated", "")).lower() == "true":
                legacy_truncated.append(r["case_id"])
        ev.append({"benchmark_id": r["case_id"], "status": "success",
                   "retrieval_json": json.dumps(seen, ensure_ascii=False)})
        ev_nli.append({"benchmark_id": r["case_id"], "status": "success", "retrieval_json": json.dumps(
            [{"id": f"{c['id']}~{j}", "text": w} for c in seen for j, w in enumerate(windows(c["text"]))],
            ensure_ascii=False)})
    if bad_ctx:
        raise SystemExit(f"context length differs from generation for {len(bad_ctx)} cases, e.g. {bad_ctx[:3]}")
    if changed:
        print(f"reference answers taken from {a.gold} for: {', '.join(sorted(changed))}")
    write_csv(a.out + "_input.csv", ["case_id", "benchmark_id", "question", "reference_answer", "answer",
                                     "gen_status"], rows)
    write_csv(a.out + "_evidence.csv", ["benchmark_id", "status", "retrieval_json"], ev)
    write_csv(a.out + "_evidence_nli.csv", ["benchmark_id", "status", "retrieval_json"], ev_nli)
    n_win = sum(len(json.loads(e["retrieval_json"])) for e in ev_nli)
    if legacy_truncated:
        print(f"WARNING: {len(legacy_truncated)} legacy truncated rows lack exact-context provenance; "
              f"their evidence was reconstructed from whole chunks, e.g. {legacy_truncated[:3]}")
    print(f"{len(rows)} cases -> {a.out}_input.csv / _evidence.csv / _evidence_nli.csv "
          f"(context verified; exact saved contexts={exact_contexts}; "
          f"{n_win / len(ev_nli):.1f} NLI windows per case)")


def numeric(a):
    ref = m19.reference_judge(a.m19)
    out = []
    for r in read_csv(a.prefix + "_input.csv"):
        # The platform's own abstention sentence is not matched by M19 v3 is_invalid(), so the
        # generation status is used first and is_invalid() only as a fallback.
        status = ("not_found" if r.get("gen_status") == "not_found"
                  else ref.is_invalid(r["answer"]) or "success")
        rn, an = ref.number_tokens(r["reference_answer"]), ref.number_tokens(r["answer"])
        missing, extra = rn - an, an - rn
        flag = ("different_numbers" if missing and extra else "reference_numbers_missing" if missing
                else "additional_numbers_check" if extra else "")
        out.append({"case_id": r["case_id"], "answer_status": status, "n_ref_numbers": len(rn),
                    "numeric_flag": flag if status == "success" else "",
                    "missing_numbers": " ".join(sorted(missing)), "extra_numbers": " ".join(sorted(extra))})
    write_csv(a.prefix + "_numeric.csv", list(out[0]), out)
    print(f"{len(out)} rows -> {a.prefix}_numeric.csv")


JUDGE_ERROR = {"verdict": "judge_error", "score": None, "error_type": "judge_error",
               "reason": "no valid JSON from the judge model, with or without JSON mode"}


def json_fallback(create, log_path):
    """Groq's JSON mode rejects a generation that is not valid JSON with HTTP 400
    (json_validate_failed: "Failed to validate/generate JSON"). At temperature 0 the same prompt
    usually fails the same way on every retry, so M19's retry loop cannot get past it. For that call:
      1. ask again without JSON mode and with a larger token budget, drop any <think> block, and let
         M19's own parse_json extract the JSON object from the text;
      2. if that text still holds no JSON object, return verdict "judge_error" (score empty), so the
         run goes on; such cases are missing values in the analysis and are counted in the paper.
    Every use is logged (time, which step, the start of the user prompt)."""
    def log(step, kw, extra=None):
        user = next((m["content"] for m in kw.get("messages", []) if m.get("role") == "user"), "")
        rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "step": step, "user_prompt_start": user[:300]}
        rec.update(extra or {})
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def call(**kw):
        try:
            return create(**kw)
        except Exception as e:
            msg = str(e)
            if not any(t in msg for t in ("Failed to validate JSON", "Failed to generate JSON",
                                          "json_validate_failed")):
                raise
        kw2 = {k: v for k, v in kw.items() if k != "response_format"}
        kw2["max_tokens"] = max(int(kw.get("max_tokens") or 0), 6000)
        print("  JSON mode rejected the output; retrying this call without JSON mode", flush=True)
        resp = create(**kw2)
        try:
            choice = resp.choices[0]
            text = re.sub(r"<think>.*?</think>", "", choice.message.content or "", flags=re.S).strip()
        except AttributeError:
            return resp
        if re.search(r"\{.*\}", text, flags=re.S):
            choice.message.content = text
            log("plain_text", kw)
            return resp
        print("  still no JSON from the judge; recording verdict judge_error for this call", flush=True)
        log("judge_error", kw, {"finish_reason": getattr(choice, "finish_reason", ""),
                                "output_chars": len(choice.message.content or "")})
        choice.message.content = json.dumps(JUDGE_ERROR)
        return resp
    return call


def llm(a):
    adv = m19.advanced_judges(a.m19, a.model)
    pool = make_pool(a.keys_file)
    if a.extra_body:  # provider options, e.g. '{"reasoning_format": "hidden"}' for a reasoning model
        extra, create = json.loads(a.extra_body), pool._create
        pool._create = lambda **kw: create(**{**kw, "extra_body": extra})
        print("extra_body:", extra)
    comp = pool.chat.completions
    comp.create = json_fallback(comp.create, a.prefix + f"_llm{f'_{a.tag}' if a.tag else ''}_json_fallback.log")
    adv.make_client = lambda _keys_file: pool  # rotate keys; the judge code itself is unchanged
    full = adv.evidence_text
    # M19 shows the judge at most 900 characters per chunk; here the judge sees the whole text the
    # generator saw (already capped at the platform's 10,500 characters by prepare).
    adv.evidence_text = lambda chunks, max_chars=None: full(chunks, max_chars=10 ** 6)
    adv.PROMPT_VERSION += "+fullev"
    tag = f"_{a.tag}" if a.tag else ""
    ns = SimpleNamespace(input=a.prefix + "_input.csv", evidence=a.prefix + "_evidence.csv",
                         output=a.prefix + f"_llm{tag}.csv", keys_file=a.keys_file, limit=a.limit,
                         restart=False, delay=a.delay)
    print("judge prompt sha256:", m19.sha256_text(adv.LLM_SYSTEM + adv.LLM_REF_TMPL + adv.LLM_EV_TMPL)[:16],
          "| model:", adv.LLM_MODEL)
    adv.run_llm(ns)


def _force_fp32_nli():
    """transformers >= 5 loads a checkpoint in its stored dtype (dtype="auto"). The mDeBERTa NLI
    checkpoint is half precision, and half-precision matmuls on CPU are orders of magnitude slower
    (measured: ~230 s per 512-token pair). M19 calls from_pretrained without a dtype, so we pin float32
    here, without touching the M19 file; this also matches the float32 run of the ESWA benchmark."""
    import torch
    import transformers
    cls = transformers.AutoModelForSequenceClassification
    orig = cls.from_pretrained

    def from_pretrained_fp32(*args, **kw):
        kw.setdefault("dtype", torch.float32)
        mdl = orig(*args, **kw)
        print(f"NLI model dtype: {next(mdl.parameters()).dtype}", flush=True)
        return mdl

    cls.from_pretrained = from_pretrained_fp32


def nli(a):
    adv = m19.advanced_judges(a.m19)
    _force_fp32_nli()
    adv.PROMPT_VERSION += f"+win{NLI_WINDOW}"
    ns = SimpleNamespace(input=a.prefix + "_input.csv", evidence=a.prefix + "_evidence_nli.csv",
                         output=a.prefix + "_nli.csv", nli_model=a.nli_model, no_download=a.no_download,
                         batch_size=a.batch_size, limit=a.limit, restart=False)
    adv.run_nli(ns)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--m19", default=None, help="local clone of M19-RAG-Judge-Benchmark (or env M19_DIR)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--answers", required=True)
    p.add_argument("--retrieval", required=True, nargs="+", help="one or more retrieval dumps")
    p.add_argument("--gold", default="gold/gold_v2.json", help="gold version for reference answers ( = keep CSV copy)")
    p.add_argument("--out", required=True, help="output prefix")
    p = sub.add_parser("numeric")
    p.add_argument("--prefix", required=True)
    p = sub.add_parser("llm")
    p.add_argument("--prefix", required=True)
    p.add_argument("--keys-file", default="Keys.env")
    p.add_argument("--model", default="openai/gpt-oss-120b")
    p.add_argument("--tag", default="", help="suffix for the output file, e.g. qwen")
    p.add_argument("--extra-body", default="", help="JSON passed to the API as extra_body")
    p.add_argument("--delay", type=float, default=1.0)
    p.add_argument("--limit", type=int, default=0)
    p = sub.add_parser("nli")
    p.add_argument("--prefix", required=True)
    p.add_argument("--nli-model", default="MoritzLaurer/mDeBERTa-v3-base-mnli-xnli")
    p.add_argument("--no-download", action="store_true")
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)
    {"prepare": prepare, "numeric": numeric, "llm": llm, "nli": nli}[a.cmd](a)


if __name__ == "__main__":
    main()
