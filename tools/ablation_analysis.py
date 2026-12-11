"""Paired analysis of the matched-token-budget context ablation (answerable questions only).

    python tools/ablation_analysis.py --llm out/judge/ablation_llm.csv ^
        --answers out/answers/context_ablation_matched_replayed.csv --out out/judge/ablation_summary.csv

Contrasts are paired by (question, k); CIs are percentile bootstraps over questions (2,000
resamples, seed 7). Metrics: ref-correct (judge verdict vs reference), ref-score (mean judge
score), ev-correct (verdict vs the exact context shown), gen-success (not 'not_found').
Unanswerable questions are excluded: abstention is scored by rule, not by the judge.
"""
import argparse, csv, random, collections as C

UN = "بی\u200cپاسخ در متن"
S = ["pc_child_only", "pc_parent", "heading_article"]
CONTRASTS = [("pc_parent", "pc_child_only"), ("heading_article", "pc_child_only"), ("pc_parent", "heading_article")]
METRICS = {"ref_correct": "ref", "ref_score": "s", "ev_correct": "ev", "gen_success": "gen"}


def load(llm, answers):
    csv.field_size_limit(10 ** 9)
    J = {r["case_id"]: r for r in csv.DictReader(open(llm, encoding="utf-8-sig", newline=""))}
    T = C.defaultdict(dict)
    for r in csv.DictReader(open(answers, encoding="utf-8-sig", newline="")):
        if r["qtype"] == UN:
            continue
        j = J[r["case_id"]]
        T[(r["qid"], int(r["k"]))][r["strategy"]] = {
            "ref": j["llm_ref_verdict"] == "correct", "s": float(j["llm_ref_score"]),
            "ev": j["llm_ev_verdict"] == "correct", "gen": r["status"] == "success"}
    return T


def stat(T, qs, ks, m, a, b=None):
    d = [float(T[(q, k)][a][m]) - (float(T[(q, k)][b][m]) if b else 0.0) for q in qs for k in ks]
    return sum(d) / len(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--llm", required=True); ap.add_argument("--answers", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()
    T = load(a.llm, a.answers)
    qids = sorted({q for q, _ in T})
    random.seed(7)
    samples = [[random.choice(qids) for _ in qids] for _ in range(a.boot)]
    rows = []
    for name, m in METRICS.items():
        for lab, ks in [("k3", (3,)), ("k5", (5,)), ("k7", (7,)), ("pooled", (3, 5, 7))]:
            for s in S:
                rows.append(dict(metric=name, k=lab, contrast=s, estimate=round(stat(T, qids, ks, m, s), 4), lo="", hi=""))
            for x, y in CONTRASTS:
                bs = sorted(stat(T, qs, ks, m, x, y) for qs in samples)
                rows.append(dict(metric=name, k=lab, contrast=f"{x}-{y}", estimate=round(stat(T, qids, ks, m, x, y), 4),
                                 lo=round(bs[int(.025 * a.boot)], 4), hi=round(bs[int(.975 * a.boot) - 1], 4)))
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"{len(qids)} answerable questions; wrote {a.out}")


if __name__ == "__main__":
    main()
