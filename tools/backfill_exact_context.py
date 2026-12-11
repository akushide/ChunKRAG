"""Rebuild the exact context sent to the model for a LEGACY matched-budget answers CSV.

The legacy file (context_ablation_matched_fixed_deep.csv) did not store the (possibly
mid-chunk) context that was delivered to the generator. Truncation is deterministic: the
context is compose_context(chunks_by_k[k]) cut to `context_budget_tokens` tokens of the
o200k_base encoding. This tool replays that step WITHOUT any API call, verifies the replay
against the numbers stored at generation time, and writes a NEW provenance-aware CSV. The
original CSV is only read, never modified.

Checks per row (a failing row stops the run unless --allow-mismatch):
  1. chunk_ids in the CSV equal the ids in the retrieval dump for (qid, strategy, k);
  2. len(full composed context) == legacy context_chars (legacy stored the full length);
  3. token count of the replayed context == legacy context_estimated_tokens;
  4. truncation flag of the replay == legacy context_truncated.

Output rows use generate_matched_budget.FIELDS plus `context_provenance`
("reconstructed_from_legacy"), so they are never appended to by the generator. They are NOT
recorded-at-generation contexts; say so in the paper ("replayed and verified").

    $env:PYTHONPATH="src"; $env:M19_DIR="C:\\...\\M19-RAG-Judge-Benchmark"
    python tools/backfill_exact_context.py `
        --answers out/answers/context_ablation_matched_fixed_deep.csv `
        --retrieval out/retrieval/context_ablation.jsonl `
        --out out/answers/context_ablation_matched_replayed.csv
"""
import argparse
import csv
import json
import sys
from collections import Counter

from chunkrag import m19
from chunkrag.generate_matched_budget import FIELDS, context_sha256, truncate_user_content

OUT_FIELDS = FIELDS + ["context_provenance"]
PROVENANCE = "reconstructed_from_legacy"


def load_retrieval(path):
    recs = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            recs[(r["qid"], r["strategy"])] = r
    return recs


def as_bool(x):
    return str(x).strip().lower() == "true"


def replay_row(row, rec, helpers, encoding):
    """Return (new_row, problems) for one legacy row."""
    k = int(row["k"])
    chunks = rec.get("chunks_by_k", {}).get(str(k)) or rec["chunks"][:k]
    problems = []
    if [c["id"] for c in chunks] != json.loads(row["chunk_ids"]):
        problems.append("chunk_ids differ from retrieval dump")
    context = helpers["compose_context"](chunks, helpers["MAX_CONTEXT"])
    if len(context) != int(row["context_chars"]):
        problems.append(f"full context length {len(context)} != legacy context_chars {row['context_chars']}")
    budget = int(row["context_budget_tokens"])
    _, sent, n_tok, truncated = truncate_user_content(encoding, row["question"], context, budget)
    if row["context_estimated_tokens"] != "" and n_tok != int(row["context_estimated_tokens"]):
        problems.append(f"replayed tokens {n_tok} != legacy {row['context_estimated_tokens']}")
    if truncated != as_bool(row["context_truncated"]):
        problems.append(f"truncation flag {truncated} != legacy {row['context_truncated']}")
    new = {f: row.get(f, "") for f in FIELDS}
    new.update({
        "context_chars": len(sent),
        "context_original_chars": len(context),
        "context_estimated_tokens": n_tok,
        "context_truncated": truncated,
        "context_sha256": context_sha256(sent),
        "context_original_sha256": context_sha256(context),
        "context_text": sent,
        "context_provenance": PROVENANCE,
    })
    return new, problems


def backfill(rows, retrieval, helpers, encoding, allow_mismatch=False, log=print):
    out, bad = [], []
    for row in rows:
        rec = retrieval.get((row["qid"], row["strategy"]))
        if rec is None:
            bad.append((row["case_id"], "no retrieval record"))
            continue
        new, problems = replay_row(row, rec, helpers, encoding)
        if problems:
            bad.append((row["case_id"], "; ".join(problems)))
            if not allow_mismatch:
                continue
        out.append(new)
    return out, bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--answers", required=True)
    ap.add_argument("--retrieval", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--m19", default=None)
    ap.add_argument("--context-tokenizer", default="o200k_base")
    ap.add_argument("--allow-mismatch", action="store_true")
    a = ap.parse_args(argv)
    import tiktoken
    encoding = tiktoken.get_encoding(a.context_tokenizer)
    helpers, _ = m19.platform_helpers(a.m19)
    with open(a.answers, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out, bad = backfill(rows, load_retrieval(a.retrieval), helpers, encoding, a.allow_mismatch)
    print(f"rows read={len(rows)} replayed={len(out)} mismatches={len(bad)}")
    for cid, why in bad[:20]:
        print(f"  {cid}: {why}")
    if bad and not a.allow_mismatch:
        sys.exit("Mismatches found; nothing written. Inspect them or use --allow-mismatch.")
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_FIELDS)
        w.writeheader()
        w.writerows(out)
    print("truncated rows:", Counter(str(r["context_truncated"]) for r in out))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
