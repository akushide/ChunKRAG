"""Retrieval evaluation of the chunking strategies against a gold QA set.

    PYTHONPATH=src python3 -m chunkrag.retrieval_eval --gold gold/mali_v2.json --out reports/pilot_bm25_mali

Retrievers: bm25 (pure Python), e5 (exact cosine over vectors from chunkrag.embed) and hybrid
(reciprocal-rank fusion of both), always over the WHOLE corpus (all documents),
so a question can be answered by the wrong bylaw — exactly as in the deployed system.

Strategies:
  fixed_w100_o20, fixed_w200_o40, fixed_w400_o80, heading : the indexed chunk is returned.
  parent_child : children are indexed; hits are collapsed to their parents (in rank
                 order, duplicates removed) and the top-k PARENTS are returned.

Metrics, for answerable questions (type != «بی‌پاسخ در متن») at k in {3, 5, 7}:
  Hit@k     at least one gold article appears in the top-k chunks
  Recall@k  fraction of gold articles covered by the top-k chunks (all-refs questions)
  MRR@k     1 / rank of the first chunk that covers a gold article
  ctx_words mean number of words the LLM would receive (cost of the context)
A chunk "covers" an article when the article's uid is in chunk.refs (split parts
"…#2" count as the article).
"""
import argparse
import json
import math
import os
import re
from collections import Counter, defaultdict

from .normalize import match_key

KS = (3, 5, 7)
STRATEGIES = ["fixed_w100_o20", "fixed_w200_o40", "fixed_w400_o80", "heading", "parent_child"]
UNANSWERABLE = "بی‌پاسخ در متن"

STOP = set(match_key(w) for w in """
و در به از که این را با برای تا یا آن است می شود شده باشد بر هر های ها نیز ای اند بود کند
کرد خواهد دارد یک دو سه همان چه چقدر چند کدام آیا چگونه چطور چیست کیست کی چرا حداکثر حداقل
باید نمی شوند ماده تبصره بند دانشگاه
""".split())
TOKEN_RE = re.compile(r"[\w‌]+")
SUFFIXES = ("هایی", "های", "ها", "ترین", "تر", "ی")


def tokens(text):
    out = []
    for t in TOKEN_RE.findall(match_key(text)):
        if t in STOP or len(t) < 2:
            continue
        for s in SUFFIXES:                    # light, conservative stemming
            if t.endswith(s) and len(t) - len(s) >= 3:
                t = t[: -len(s)]
                break
        out.append(t)
    return out


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokens(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.len) / len(self.len)
        df = Counter(t for c in self.tf for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.post = defaultdict(list)
        for i, c in enumerate(self.tf):
            for t in c:
                self.post[t].append(i)

    def search(self, query, n):
        score = defaultdict(float)
        for t in set(tokens(query)):
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i in self.post[t]:
                f = self.tf[i][t]
                score[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
        return sorted(score, key=lambda i: (-score[i], i))[:n]


def art(uid):
    return uid.split("#")[0]


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f]


class Dense:
    """Exact cosine search over vectors written by chunkrag.embed (L2-normalised, so dot product)."""

    def __init__(self, emb_dir, name, ids_expected):
        import numpy as np
        self.np = np
        self.vecs = np.load(os.path.join(emb_dir, name + ".npy"))
        with open(os.path.join(emb_dir, name + ".ids.json"), encoding="utf-8") as f:
            ids = json.load(f)
        if ids != ids_expected:
            raise SystemExit(f"{name}: embeddings are stale (chunk ids differ); re-run chunkrag.embed")
        qv = np.load(os.path.join(emb_dir, "questions.npy"))
        with open(os.path.join(emb_dir, "questions.ids.json"), encoding="utf-8") as f:
            self.qpos = {k: i for i, k in enumerate(json.load(f))}
        self.qv = qv

    def search(self, qid, field, n):
        sims = self.vecs @ self.qv[self.qpos[f"{qid}|{field}"]]
        top = self.np.argsort(-sims, kind="stable")[:n]
        return [int(i) for i in top]


def rrf(rankings, n, k=60):
    """Reciprocal-rank fusion of several ranked index lists."""
    score = defaultdict(float)
    for r in rankings:
        for rank, i in enumerate(r, 1):
            score[i] += 1.0 / (k + rank)
    return sorted(score, key=lambda i: (-score[i], i))[:n]


def make_ranker(docs, retriever, emb_dir, emb_name, field):
    """-> function(question_dict, n) returning ranked indices into docs."""
    if retriever in ("bm25", "hybrid"):
        bm = BM25([d["text"] for d in docs])
    if retriever in ("e5", "hybrid"):
        dn = Dense(emb_dir, emb_name, [d["id"] for d in docs])
    if retriever == "bm25":
        return lambda q, n: bm.search(q[field], n)
    if retriever == "e5":
        return lambda q, n: dn.search(q["id"], field, n)
    if retriever == "hybrid":
        return lambda q, n: rrf([bm.search(q[field], 200), dn.search(q["id"], field, 200)], n)
    raise ValueError(retriever)


def retrieve(strategy, chunks_dir, questions, kmax, field="question", retriever="bm25", emb_dir="out/emb"):
    """-> {qid: [chunk, ...]} top-kmax chunks (parents for parent_child)."""
    if strategy == "parent_child":
        children = load(os.path.join(chunks_dir, "pc_children.jsonl"))
        parents = {p["id"]: p for p in load(os.path.join(chunks_dir, "pc_parents.jsonl"))}
        rank = make_ranker(children, retriever, emb_dir, "pc_children", field)
        res = {}
        for q in questions:
            seen, out = set(), []
            for i in rank(q, 200):
                pid = children[i]["parent_id"]
                if pid not in seen:
                    seen.add(pid)
                    out.append(parents[pid])
                if len(out) == kmax:
                    break
            res[q["id"]] = out
        return res
    chunks = load(os.path.join(chunks_dir, strategy + ".jsonl"))
    rank = make_ranker(chunks, retriever, emb_dir, strategy, field)
    return {q["id"]: [chunks[i] for i in rank(q, kmax)] for q in questions}


def dump(path, strategy, field, retriever, results):
    """Append the top-kmax chunks per question; the generation stage reads this file."""
    with open(path, "a", encoding="utf-8") as f:
        for qid, chunks in results.items():
            f.write(json.dumps({"qid": qid, "strategy": strategy, "field": field, "retriever": retriever,
                                "chunks": [{"id": c["id"], "text": c["text"], "n_words": c["n_words"],
                                            "refs": [r["uid"] for r in c["refs"]]} for c in chunks]},
                               ensure_ascii=False) + "\n")


def evaluate(questions, results):
    rows, per_q = {}, {}
    ans = [q for q in questions if q["type"] != UNANSWERABLE and q["refs"]]
    for k in KS:
        hit = rec = mrr = ctx = 0.0
        for q in ans:
            gold = {art(r) for r in q["refs"]}
            top = results[q["id"]][:k]
            covered, first = set(), 0
            for rank, c in enumerate(top, 1):
                cov = {art(r["uid"]) for r in c["refs"]} & gold
                if cov and not first:
                    first = rank
                covered |= cov
            hit += bool(covered)
            rec += len(covered) / len(gold)
            mrr += 1 / first if first else 0
            ctx += sum(c["n_words"] for c in top)
            if k == max(KS):
                per_q[q["id"]] = {"first_rank": first, "covered": sorted(covered), "missing": sorted(gold - covered),
                                  "top_refs": [[art(r["uid"]) for r in c["refs"]] for c in top]}
        n = len(ans)
        rows[k] = {"Hit": hit / n, "Recall": rec / n, "MRR": mrr / n, "ctx_words": ctx / n}
    return rows, per_q, len(ans)


def by_group(questions, results, field):
    out = {}
    for g in sorted({q[field] for q in questions if q["type"] != UNANSWERABLE}):
        sub = [q for q in questions if q[field] == g]
        out[g] = evaluate(sub, results)[0]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default="gold/mali_v2.json")
    ap.add_argument("--chunks", default="out/chunks")
    ap.add_argument("--out", default="reports/pilot_bm25_mali")
    ap.add_argument("--field", default="question", help="question | question_user")
    ap.add_argument("--retriever", default="bm25", choices=["bm25", "e5", "hybrid"])
    ap.add_argument("--emb", default="out/emb", help="directory written by chunkrag.embed")
    ap.add_argument("--dump", help="also write top-7 chunks per question/strategy to this .jsonl (overwritten)")
    a = ap.parse_args(argv)
    with open(a.gold, encoding="utf-8") as f:
        qs = json.load(f)

    summary, details, groups = {}, {}, {}
    if a.dump and os.path.exists(a.dump):
        os.remove(a.dump)
    for s in STRATEGIES:
        res = retrieve(s, a.chunks, qs, max(KS), a.field, a.retriever, a.emb)
        if a.dump:
            dump(a.dump, s, a.field, a.retriever, res)
        summary[s], details[s], n = evaluate(qs, res)
        groups[s] = {"type": by_group(qs, res, "type"), "difficulty": by_group(qs, res, "difficulty")}

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out + ".json", "w", encoding="utf-8") as f:
        json.dump({"n_answerable": n, "summary": summary, "groups": groups, "per_question": details},
                  f, ensure_ascii=False, indent=1)

    L = [f"# Retrieval evaluation ({a.retriever}) — {os.path.basename(a.gold)} — field: {a.field}", "",
         f"Answerable questions: {n} of {len(qs)} (unanswerable excluded). Corpus: all documents.", ""]
    for k in KS:
        L += [f"## k = {k}", "", "| strategy | Hit@k | Recall@k | MRR@k | context words |", "|---|---|---|---|---|"]
        for s in STRATEGIES:
            r = summary[s][k]
            L.append(f"| {s} | {r['Hit']:.3f} | {r['Recall']:.3f} | {r['MRR']:.3f} | {r['ctx_words']:.0f} |")
        L.append("")
    for field in ("type", "difficulty"):
        L += [f"## Recall@5 by {field}", "", "| strategy | " + " | ".join(groups[STRATEGIES[0]][field]) + " |",
              "|---|" + "---|" * len(groups[STRATEGIES[0]][field])]
        for s in STRATEGIES:
            L.append(f"| {s} | " + " | ".join(f"{v[5]['Recall']:.2f}" for v in groups[s][field].values()) + " |")
        L.append("")
    L += ["## Questions missed by every strategy at k = 7", ""]
    for qid in details[STRATEGIES[0]]:
        if all(details[s][qid]["missing"] for s in STRATEGIES):
            q = next(x for x in qs if x["id"] == qid)
            L.append(f"- {qid} ({q['type']}): missing {', '.join(details['heading'][qid]['missing'])} — {q[a.field]}")
    with open(a.out + ".md", "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
