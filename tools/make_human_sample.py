"""Stratified, blinded sample of judged answers for human validation of the LLM judges.

Population: cases judged by BOTH LLM judges, answerable questions, answer given (no abstention).
Strata: strategy (5) x judge pattern (4):
  A both judges "correct"
  B both "incorrect" with a material error type (contradiction/numerical/conditional/irrelevant)
  C both "incorrect", at least one of them "omission" only
  D the judges disagree (one correct, one incorrect)
5 cases per stratum = 100, at most one case per question within a strategy, seed fixed.
Writes the blinded sheet rows (no strategy, k or verdicts) and a key with stratum sizes for weighting.

    python tools/make_human_sample.py                       # first sample: H001-H100 (Mali, FM)
    python tools/make_human_sample.py --bylaw NoFM --per 2 --start 101 --append
                                                            # supplement: H101-H140 (NoFM), 26 Nov 2026
"""
import argparse
import csv, json, random, collections, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
MAT = {"contradiction", "numerical", "conditional", "irrelevant"}
STRATS = ["fixed_w100_o20", "fixed_w200_o40", "fixed_w400_o80", "heading", "parent_child"]
PER = 5
SEED = 20261125


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


def pattern(a, b):
    va, vb = a["llm_ref_verdict"], b["llm_ref_verdict"]
    if "judge_error" in (va, vb):
        return None
    if va == vb == "correct":
        return "A"
    if va == vb == "incorrect":
        ma, mb = a["llm_ref_error_type"] in MAT, b["llm_ref_error_type"] in MAT
        return "B" if ma and mb else "C"
    return "D"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--bylaw", default="", help="only questions of this bylaw (Mali, FM, NoFM)")
    ap.add_argument("--per", type=int, default=PER)
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--append", action="store_true")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args(argv)
    ans = read(P("out", "answers", "e5_question_user.csv"))
    gpt = read(P("out", "judge", "e5_question_user_llm.csv"))
    qw = read(P("out", "judge", "e5_question_user_llm_qwen.csv"))
    gold = {q["id"]: q for q in json.load(open(P("gold", "gold_v2.json"), encoding="utf-8"))}
    args_bylaw = args.bylaw
    per, start = args.per, args.start
    pool = collections.defaultdict(list)
    for c in gpt:
        if c not in qw:
            continue
        a = ans[c]
        if gold[a["qid"]]["type"] == "بی‌پاسخ در متن" or a["status"] == "not_found":
            continue
        if args_bylaw and a["bylaw"] != args_bylaw:
            continue
        p = pattern(gpt[c], qw[c])
        if p:
            pool[(a["strategy"], p)].append(c)
    rng = random.Random(args.seed)
    picked = []
    for s in STRATS:
        used = set()
        for p in "ABCD":
            cands = sorted(pool[(s, p)])
            rng.shuffle(cands)
            n = 0
            for c in cands:
                if ans[c]["qid"] in used:
                    continue
                picked.append((s, p, c)); used.add(ans[c]["qid"]); n += 1
                if n == per:
                    break
    rng.shuffle(picked)
    rows, key = [], []
    for i, (s, p, c) in enumerate(picked, 1):
        a, q = ans[c], gold[ans[c]["qid"]]
        sid = f"H{start + i - 1:03d}"
        rows.append({"sample_id": sid, "question_user": q["question_user"], "reference_answer": q["answer"],
                     "refs": "; ".join(q["refs"]), "answer": a["answer"].strip()})
        key.append({"sample_id": sid, "case_id": c, "qid": a["qid"], "strategy": s, "k": a["k"], "stratum": p,
                    "stratum_size": len(pool[(s, p)]), "gpt_verdict": gpt[c]["llm_ref_verdict"],
                    "gpt_error": gpt[c]["llm_ref_error_type"], "qwen_verdict": qw[c]["llm_ref_verdict"],
                    "qwen_error": qw[c]["llm_ref_error_type"]})
    os.makedirs(P("out", "human"), exist_ok=True)
    for name, data in (("sample_blind.csv", rows), ("sample_key.csv", key)):
        path = P("out", "human", name)
        mode = "a" if args.append and os.path.exists(path) else "w"
        with open(path, mode, encoding="utf-8-sig" if mode == "w" else "utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            if mode == "w":
                w.writeheader()
            w.writerows(data)
    print(len(rows), "cases;", collections.Counter((k["strategy"], k["stratum"]) for k in key).most_common(3))
    print({p: sum(len(pool[(s, p)]) for s in STRATS) for p in "ABCD"})


if __name__ == "__main__":
    main()
