"""Two-stage, document-aware retrieval for questions whose answer spans two documents.

    PYTHONPATH=src python -m chunkrag.two_stage --retriever e5 --field question_user \
        --emb out/emb --dump out/retrieval/e5_question_user_2s.jsonl --out reports/two_stage_e5

Stage 1 is the ordinary retrieval of retrieval_eval (whole corpus, same ranker, same strategy).
Stage 2 decides which OTHER documents the answer also needs, from two signals that are fixed in
advance and identical for every question (no per-question tuning, no LLM):

  xref   the stage-1 chunks explicitly refer to another document: a bylaw named by its title
         («آیین‌نامه مالی و معاملاتی», «آیین‌نامه استخدامی اعضای [غیر] هیئت علمی») or the
         annual cabinet decree on transaction thresholds («نصاب معاملات … هیئت وزیران»);
  route  the question itself names the people of a bylaw (استاد / عضو هیئت علمی → FM,
         کارمند / کارکنان / غیر هیئت علمی → NoFM) or the decree year (۱۴۰۵ → Nesab1405).

For every needed document, an anchor is taken from stage 1 (the chunk that names the document, or
the best chunk from another document), and the best chunk of the needed document for question +
anchor replaces the lowest-ranked stage-1 chunk unless it is already in the top-k.
k stays fixed, so the context budget is unchanged; at most MAX_ADD chunks are replaced and at
least one stage-1 chunk is kept. Cases whose top-k does not change reuse the baseline answer,
so only changed cases need new generation and judging.

The dump has the same format as retrieval_eval --dump plus `chunks_by_k` (the final list for each
k), which generate.py uses when present; retriever is written as "<retriever>_2s" so case ids
never collide with the baseline. This experiment was added after the main analysis (exploratory,
see docs/analysis_plan.md, amendment of 27 Nov).
"""
import argparse
import json
import os
import re

from .retrieval_eval import BM25, KS, STRATEGIES, UNANSWERABLE, Dense, art, load

MAX_ADD = 2
_H = r"هی[اأئ]ت"
_Z = r"[‌\s]*"
_AIN = rf"آیین{_Z}نامه"
DOC_REFS = {
    "Mali": re.compile(rf"{_AIN}{_Z}(?:های{_Z})?مالی\s*و\s*معاملاتی"),
    "FM": re.compile(rf"{_AIN}{_Z}استخدامی\s*اعضای\s*{_H}{_Z}علمی"),
    "NoFM": re.compile(rf"{_AIN}{_Z}استخدامی\s*(?:اعضای|کارکنان)\s*غیر{_Z}{_H}{_Z}علمی"),
    "Nesab1405": re.compile(rf"نصاب[^.\n]{{0,40}}{_H}{_Z}وزیران|{_H}{_Z}وزیران[^.\n]{{0,40}}نصاب"),
}
_NON_FACULTY = re.compile(rf"غیر{_Z}{_H}{_Z}علمی")
QUESTION_ROUTES = {
    "FM": re.compile(rf"استاد|اساتید|{_H}{_Z}علمی"),       # checked after removing «غیر هیئت علمی»
    "NoFM": re.compile(r"کارمند|کارکنان"),                   # plus any «غیر هیئت علمی»
    "Nesab1405": re.compile(r"۱۴۰۵|1405"),
}
HEADER = re.compile(r"^\[[^\]\n]*\]\n?")


def body(text):
    """Chunk text without the «[document | chapter]» header that every chunk starts with."""
    return HEADER.sub("", text, count=1)


def routed_docs(question):
    rest = _NON_FACULTY.sub(" ", question)
    out = [d for d, rx in QUESTION_ROUTES.items() if rx.search(rest)]
    if rest != question and "NoFM" not in out:
        out.insert(1 if "FM" in out else 0, "NoFM")
    return out


class Index:
    """Stage-1 ranking plus the restricted stage-2 search for one chunking strategy.

    Units are what is indexed (chunks, or children for parent_child); items are what is
    returned (the chunk itself, or the child's parent). Stage 2 scores the units of one document
    against the question AND an anchor chunk from stage 1: for e5 the sum of the two cosine
    similarities (passage vectors already stored by chunkrag.embed, so nothing new is encoded),
    for bm25 a query made of the question text plus the anchor text.
    """

    def __init__(self, strategy, chunks_dir, field, retriever, emb_dir):
        self.field, self.retriever = field, retriever
        if strategy == "parent_child":
            self.units = load(os.path.join(chunks_dir, "pc_children.jsonl"))
            parents = {p["id"]: p for p in load(os.path.join(chunks_dir, "pc_parents.jsonl"))}
            self.item_of = [parents[u["parent_id"]] for u in self.units]
            name = "pc_children"
        else:
            self.units = load(os.path.join(chunks_dir, strategy + ".jsonl"))
            self.item_of = self.units
            name = strategy
        self.units_of_item = {}
        for i, it in enumerate(self.item_of):
            self.units_of_item.setdefault(it["id"], []).append(i)
        self.by_doc = {}
        for i, u in enumerate(self.units):
            self.by_doc.setdefault(u["doc_id"], []).append(i)
        if retriever == "e5":
            import numpy as np
            self.np = np
            self.dense = Dense(emb_dir, name, [u["id"] for u in self.units])
            self._rank = lambda q, n: self.dense.search(q["id"], field, n)
        elif retriever == "bm25":
            self.bm = BM25([u["text"] for u in self.units])
            self._rank = lambda q, n: self.bm.search(q[field], n)
        else:
            raise SystemExit("two_stage supports --retriever e5 or bm25")

    def ranked(self, q):
        out, seen = [], set()
        for i in self._rank(q, len(self.units)):
            it = self.item_of[i]
            if it["id"] not in seen:
                seen.add(it["id"])
                out.append(it)
        return out

    def best_in_doc(self, q, doc, anchor=None):
        """Best item of `doc` for the question (+ anchor); None if the document has no units."""
        idx = self.by_doc.get(doc)
        if not idx:
            return None
        if self.retriever == "e5":
            d = self.dense
            sub = d.vecs[idx]
            score = sub @ d.qv[d.qpos[f"{q['id']}|{self.field}"]]
            if anchor is not None:
                av = d.vecs[self.units_of_item[anchor["id"]]].mean(axis=0)
                score = score + sub @ (av / self.np.linalg.norm(av))
            return self.item_of[idx[int(self.np.argmax(score))]]
        text = q[self.field] + (" " + body(anchor["text"]) if anchor is not None else "")
        allowed = set(idx)
        for i in self.bm.search(text, len(self.units)):
            if i in allowed:
                return self.item_of[i]
        return self.item_of[idx[0]]


def two_stage(ranked, k, question, best_in_doc, max_add=MAX_ADD, protect_anchors=False):
    """ranked: stage-1 items (whole corpus); best_in_doc(doc, anchor) -> item or None.

    -> (final top-k, info). Needed documents come from the question (route) and from explicit
    references in the stage-1 chunks (xref). The anchor is the stage-1 chunk that names the
    document (xref) or the best stage-1 chunk from another document (route). The best item of the
    needed document for question + anchor is added unless it is already in the top-k; added items
    replace the lowest-ranked stage-1 items, so k is unchanged.
    """
    base = ranked[:k]
    route = routed_docs(question)
    xref, anchors = [], {}
    for c in base:
        t = body(c["text"])
        for d, rx in DOC_REFS.items():
            if d != c["doc_id"] and d not in anchors and rx.search(t):
                anchors[d] = c
                xref.append(d)
    for d in route:
        if d not in anchors:
            anchors[d] = next((c for c in base if c["doc_id"] != d), None)
    taken = {c["id"] for c in base}
    adds = []
    for d in dict.fromkeys(route + xref):
        c = best_in_doc(d, anchors[d])
        if c is not None and c["id"] not in taken:
            taken.add(c["id"])
            adds.append(c)
    if protect_anchors:
        # v2 (28 Nov): never drop a chunk that motivated an addition; replace the lowest-ranked others
        keep = {anchors[d]["id"] for d in anchors if anchors[d] is not None}
        droppable = [c for c in reversed(base) if c["id"] not in keep]
        adds = adds[:min(max_add, len(droppable), k - 1)]
        drop = {c["id"] for c in droppable[:len(adds)]}
        final = [c for c in base if c["id"] not in drop] + adds
    else:
        adds = adds[:min(max_add, k - 1)]
        final = base[:k - len(adds)] + adds
    return final, {"xref": xref, "route": route, "added": [c["doc_id"] for c in adds],
                   "changed": [c["id"] for c in final] != [c["id"] for c in base]}


def coverage(chunks, gold):
    return {art(r["uid"]) for c in chunks for r in c["refs"]} & gold


def slim(c):
    return {"id": c["id"], "text": c["text"], "n_words": c["n_words"], "refs": [r["uid"] for r in c["refs"]]}


def run(a):
    qs = json.load(open(a.gold, encoding="utf-8"))
    ans = [q for q in qs if q["type"] != UNANSWERABLE and q["refs"]]
    cross = {q["id"] for q in ans if len({r.split("/")[0] for r in q["refs"]}) > 1}
    if a.dump and os.path.exists(a.dump):
        os.remove(a.dump)
    stats, per_q = {}, {}
    for s in STRATEGIES:
        index = Index(s, a.chunks, a.field, a.retriever, a.emb)
        ranking = {}
        for q in qs:
            ranking[q["id"]] = index.ranked(q)
            by_k, info_k = {}, {}
            for k in KS:
                final, info = two_stage(ranking[q["id"]], k, q[a.field],
                                        lambda d, anc, q=q: index.best_in_doc(q, d, anc),
                                        protect_anchors=a.protect_anchors)
                by_k[str(k)], info_k[str(k)] = final, info
                if q in ans:
                    gold = {art(r) for r in q["refs"]}
                    grp = "cross" if q["id"] in cross else "single"
                    st = stats.setdefault((s, k, grp), {"n": 0, "base_rec": 0.0, "two_rec": 0.0, "base_all": 0,
                                                        "two_all": 0, "changed": 0, "lost": 0, "gained": 0})
                    b, t = coverage(ranking[q["id"]][:k], gold), coverage(final, gold)
                    st["n"] += 1
                    st["base_rec"] += len(b) / len(gold)
                    st["two_rec"] += len(t) / len(gold)
                    st["base_all"] += b == gold
                    st["two_all"] += t == gold
                    st["changed"] += info["changed"]
                    st["lost"] += bool(b - t)
                    st["gained"] += bool(t - b)
                    if q["id"] in cross:
                        per_q.setdefault(q["id"], {})[f"{s}|k{k}"] = {
                            "base": sorted(b), "two": sorted(t), **info}
            if a.dump:
                with open(a.dump, "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "qid": q["id"], "strategy": s, "field": a.field, "retriever": a.retriever + a.suffix,
                        "chunks": [slim(c) for c in ranking[q["id"]][:max(KS)]],
                        "chunks_by_k": {k: [slim(c) for c in v] for k, v in by_k.items()},
                        "two_stage": info_k}, ensure_ascii=False) + "\n")
    report(a, qs, stats, per_q, cross)


def report(a, qs, stats, per_q, cross):
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out + ".json", "w", encoding="utf-8") as f:
        json.dump({"stats": {"|".join(map(str, k)): v for k, v in stats.items()}, "per_question": per_q},
                  f, ensure_ascii=False, indent=1)
    L = [f"# Two-stage document-aware retrieval ({a.retriever}, field {a.field})", "",
         f"Cross-document questions: {len(cross)} ({', '.join(sorted(cross))}). "
         "Single-document answerable questions are shown to check for harm.", "",
         "Recall = share of gold articles in the top-k; all = every gold article retrieved; "
         "changed = cases whose top-k differs from stage 1; lost = cases that lose a gold article.", ""]
    for grp in ("cross", "single"):
        L += [f"## {grp}-document questions", "",
              "| strategy | k | n | recall 1-stage | recall 2-stage | all 1-stage | all 2-stage | changed | gained | lost |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for s in STRATEGIES:
            for k in KS:
                st = stats[(s, k, grp)]
                n = st["n"]
                L.append(f"| {s} | {k} | {n} | {st['base_rec'] / n:.3f} | {st['two_rec'] / n:.3f} | "
                         f"{st['base_all']} | {st['two_all']} | {st['changed']} | {st['gained']} | {st['lost']} |")
        L.append("")
    L += ["## Cross-document questions, case by case (k = 5)", "",
          "| question | strategy | 1-stage | 2-stage | route | xref | added |", "|---|---|---|---|---|---|---|"]
    for qid in sorted(per_q):
        for s in STRATEGIES:
            r = per_q[qid][f"{s}|k5"]
            L.append(f"| {qid} | {s} | {', '.join(r['base'])} | {', '.join(r['two'])} | {', '.join(r['route'])} | "
                     f"{', '.join(r['xref'])} | {', '.join(r['added'])} |")
    with open(a.out + ".md", "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L[:60]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gold", default="gold/gold_v2.json")
    ap.add_argument("--chunks", default="out/chunks")
    ap.add_argument("--field", default="question_user")
    ap.add_argument("--retriever", default="e5", choices=["bm25", "e5", "hybrid"])
    ap.add_argument("--emb", default="out/emb")
    ap.add_argument("--dump", help="write final contexts here (.jsonl, overwritten)")
    ap.add_argument("--out", default="reports/two_stage_e5")
    ap.add_argument("--suffix", default="_2s", help="appended to the retriever name in the dump (case ids)")
    ap.add_argument("--protect-anchors", action="store_true",
                    help="v2: never replace the stage-1 chunk that names the added document (or the route anchor)")
    run(ap.parse_args(argv))


if __name__ == "__main__":
    main()
