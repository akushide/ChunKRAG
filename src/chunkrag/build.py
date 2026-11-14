"""Run stage 1 (audit) and stage 2 (chunking) for every registered document.

    python -m chunkrag.build --data data --out out
"""
import argparse
import json
import os
import statistics as st

from . import audit as audit_mod
from . import config
from .chunkers import chunk_fixed, chunk_heading, chunk_parent_child
from .normalize import n_words
from .parser import parse_markdown


def write_jsonl(path, records):
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def describe(name, recs):
    w = [r["n_words"] for r in recs]
    multi = sum(len(r["refs"]) > 1 for r in recs)
    return {"name": name, "chunks": len(recs), "min": min(w), "median": int(st.median(w)),
            "mean": round(st.mean(w), 1), "p95": sorted(w)[int(len(w) * 0.95) - 1], "max": max(w),
            "multi_article": multi}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="out")
    args = ap.parse_args(argv)
    os.makedirs(os.path.join(args.out, "chunks"), exist_ok=True)

    docs, audits, missing = [], [], []
    for fname, (doc_id, title) in config.DOCS.items():
        path = os.path.join(args.data, fname)
        if not os.path.exists(path):
            missing.append(fname)
            continue
        with open(path, encoding="utf-8") as f:
            source = f.read()
        doc = parse_markdown(source, doc_id, title)
        docs.append(doc)
        audits.append(audit_mod.audit(doc, source))

    with open(os.path.join(args.out, "audit.md"), "w", encoding="utf-8") as f:
        f.write(audit_mod.to_markdown(audits))

    # the structured corpus itself (one record per article) — this is the dataset
    write_jsonl(os.path.join(args.out, "articles.jsonl"), [
        {"uid": a.uid, "doc_id": a.doc_id, "doc_title": d.title, "chapter": a.chapter, "section": a.section,
         "article": a.name, "article_no": a.number, "title": a.title, "label": a.label,
         "text": "\n".join(b.text for b in a.blocks), "n_words": sum(n_words(b.text) for b in a.blocks),
         "n_tables": sum(b.kind == "table" for b in a.blocks)}
        for d in docs for a in d.articles])

    stats = []
    for size, overlap in config.FIXED_CONFIGS:
        recs = [r for d in docs for r in chunk_fixed(d, size, overlap)]
        name = f"fixed_w{size}_o{overlap}"
        write_jsonl(os.path.join(args.out, "chunks", name + ".jsonl"), recs)
        stats.append(describe(name, recs))
    recs = [r for d in docs for r in chunk_heading(d, config.HEADING_MAX_WORDS)]
    write_jsonl(os.path.join(args.out, "chunks", "heading.jsonl"), recs)
    stats.append(describe("heading", recs))
    parents, children = [], []
    for d in docs:
        p, c = chunk_parent_child(d, config.PARENT_MAX_WORDS, config.CHILD_WORDS, config.CHILD_OVERLAP)
        parents += p
        children += c
    write_jsonl(os.path.join(args.out, "chunks", "pc_parents.jsonl"), parents)
    write_jsonl(os.path.join(args.out, "chunks", "pc_children.jsonl"), children)
    stats += [describe("pc_children (indexed)", children), describe("pc_parents (given to LLM)", parents)]

    lines = ["| strategy | chunks | min | median | mean | p95 | max | chunks spanning >1 article |",
             "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {s['name']} | {s['chunks']} | {s['min']} | {s['median']} | {s['mean']} | {s['p95']} | {s['max']} | {s['multi_article']} |"
              for s in stats]
    with open(os.path.join(args.out, "chunk_stats.md"), "w", encoding="utf-8") as f:
        f.write("Sizes are in words.\n\n" + "\n".join(lines) + "\n")
    print("\n".join(lines))
    for a in audits:
        print(a["doc_id"], a["stats"], "findings:", len(a["findings"]))
    if missing:
        print("NOT FOUND (skipped):", ", ".join(missing))


if __name__ == "__main__":
    main()
