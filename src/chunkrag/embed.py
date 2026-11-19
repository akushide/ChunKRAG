"""Dense embeddings of all chunk sets and gold questions (multilingual-e5-large, CPU is fine).

    PYTHONPATH=src python -m chunkrag.embed --model "C:/models/multilingual-e5-large" \
        --chunks out/chunks --gold gold/gold_v2.json --out out/emb

Same model as the M19 platform (github.com/akushide/M19-RAG-Judge-Benchmark), but with the
prefixes E5 was trained with: "passage: " for chunks and "query: " for questions.
Vectors are L2-normalised and stored as float32 .npy (+ ids .json); retrieval is exact cosine
(dot product) in retrieval_eval.py, so no vector database is needed for ~1.5k vectors.

Resumable: a set whose .npy exists and whose source checksum matches is skipped.
Indexed sets: the three fixed-window sets, heading, and pc_children (parents are not embedded;
parent_child retrieval ranks children and returns their parents).
"""
import argparse
import hashlib
import json
import os
import time

import numpy as np

INDEXED = ["fixed_w100_o20", "fixed_w200_o40", "fixed_w400_o80", "heading", "pc_children"]
FIELDS = ["question", "question_user"]
PASSAGE, QUERY = "passage: ", "query: "


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f]


class STEncoder:
    """sentence-transformers wrapper; imported lazily so the rest of the package needs no torch."""

    def __init__(self, model_path, device="cpu", batch_size=16):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_path, device=device)
        self.batch_size = batch_size
        self.name = os.path.basename(os.path.normpath(model_path))

    def encode(self, texts):
        return self.model.encode(texts, batch_size=self.batch_size, normalize_embeddings=True,
                                 show_progress_bar=True, convert_to_numpy=True).astype(np.float32)


def save_set(out_dir, name, ids, vecs, meta):
    np.save(os.path.join(out_dir, name + ".npy"), vecs)
    with open(os.path.join(out_dir, name + ".ids.json"), "w", encoding="utf-8") as f:
        json.dump(ids, f, ensure_ascii=False)
    with open(os.path.join(out_dir, name + ".meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)


def up_to_date(out_dir, name, checksum):
    try:
        with open(os.path.join(out_dir, name + ".meta.json"), encoding="utf-8") as f:
            return json.load(f).get("source_sha256") == checksum and \
                os.path.exists(os.path.join(out_dir, name + ".npy"))
    except FileNotFoundError:
        return False


def run(encoder, chunks_dir, gold_path, out_dir, force=False):
    os.makedirs(out_dir, exist_ok=True)
    jobs = [(n, os.path.join(chunks_dir, n + ".jsonl")) for n in INDEXED] + [("questions", gold_path)]
    for name, src in jobs:
        checksum = sha256_file(src)
        if not force and up_to_date(out_dir, name, checksum):
            print(f"skip {name}: up to date")
            continue
        if name == "questions":
            qs = json.load(open(src, encoding="utf-8"))
            ids = [f"{q['id']}|{f}" for q in qs for f in FIELDS]
            texts = [QUERY + q[f] for q in qs for f in FIELDS]
        else:
            rows = load_jsonl(src)
            ids = [r["id"] for r in rows]
            texts = [PASSAGE + r["text"] for r in rows]
        t0 = time.time()
        print(f"encoding {name}: {len(texts)} texts ...")
        vecs = encoder.encode(texts)
        save_set(out_dir, name, ids, vecs, {
            "model": getattr(encoder, "name", "?"), "prefix": QUERY if name == "questions" else PASSAGE,
            "n": len(ids), "dim": int(vecs.shape[1]), "source": os.path.basename(src),
            "source_sha256": checksum, "seconds": round(time.time() - t0, 1)})
        print(f"  done in {time.time() - t0:.0f}s")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="local path or HF id of multilingual-e5-large")
    ap.add_argument("--chunks", default="out/chunks")
    ap.add_argument("--gold", default="gold/gold_v2.json")
    ap.add_argument("--out", default="out/emb")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    run(STEncoder(a.model, a.device, a.batch_size), a.chunks, a.gold, a.out, a.force)


if __name__ == "__main__":
    main()
