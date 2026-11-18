"""Stage 3: judging generated answers with the validated M19 judges (read-only reuse).

    PYTHONPATH=src python -m chunkrag.judge prepare --answers out/answers/e5_question_user.csv \
        --retrieval out/retrieval/e5_question_user.jsonl --out out/judge/e5_question_user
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
import json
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


def prepare(a):
    contexts = {}
    with open(a.retrieval, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            contexts[(r["qid"], r["strategy"])] = r["chunks"]
    rows, ev = [], []
    for r in read_csv(a.answers):
        chunks = contexts[(r["qid"], r["strategy"])][: int(r["k"])]
        rows.append({"case_id": r["case_id"], "benchmark_id": r["case_id"], "question": r["question"],
                     "reference_answer": r["reference_answer"], "answer": r["answer"],
                     "gen_status": r["status"]})
        ev.append({"benchmark_id": r["case_id"], "status": "success", "retrieval_json": json.dumps(
            [{"id": c["id"], "text": c["text"]} for c in chunks], ensure_ascii=False)})
    write_csv(a.out + "_input.csv", ["case_id", "benchmark_id", "question", "reference_answer", "answer",
                                     "gen_status"], rows)
    write_csv(a.out + "_evidence.csv", ["benchmark_id", "status", "retrieval_json"], ev)
    print(f"{len(rows)} cases -> {a.out}_input.csv / _evidence.csv")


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


def llm(a):
    adv = m19.advanced_judges(a.m19, a.model)
    pool = make_pool(a.keys_file)
    adv.make_client = lambda _keys_file: pool  # rotate keys; the judge code itself is unchanged
    tag = f"_{a.tag}" if a.tag else ""
    ns = SimpleNamespace(input=a.prefix + "_input.csv", evidence=a.prefix + "_evidence.csv",
                         output=a.prefix + f"_llm{tag}.csv", keys_file=a.keys_file, limit=a.limit,
                         restart=False, delay=a.delay)
    print("judge prompt sha256:", m19.sha256_text(adv.LLM_SYSTEM + adv.LLM_REF_TMPL + adv.LLM_EV_TMPL)[:16],
          "| model:", adv.LLM_MODEL)
    adv.run_llm(ns)


def nli(a):
    adv = m19.advanced_judges(a.m19)
    ns = SimpleNamespace(input=a.prefix + "_input.csv", evidence=a.prefix + "_evidence.csv",
                         output=a.prefix + "_nli.csv", nli_model=a.nli_model, no_download=a.no_download,
                         batch_size=a.batch_size, limit=a.limit, restart=False)
    adv.run_nli(ns)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--m19", default=None, help="local clone of M19-RAG-Judge-Benchmark (or env M19_DIR)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--answers", required=True)
    p.add_argument("--retrieval", required=True)
    p.add_argument("--out", required=True, help="output prefix")
    p = sub.add_parser("numeric")
    p.add_argument("--prefix", required=True)
    p = sub.add_parser("llm")
    p.add_argument("--prefix", required=True)
    p.add_argument("--keys-file", default="Keys.env")
    p.add_argument("--model", default="openai/gpt-oss-120b")
    p.add_argument("--tag", default="", help="suffix for the output file, e.g. qwen")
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
