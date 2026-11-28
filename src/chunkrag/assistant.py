"""Bylaw assistant of the National University of Skills: a local chat window over the ChunKRAG pipeline.

    set M19_DIR=C:/path/M19-RAG-Judge-Benchmark
    python -m chunkrag.assistant --model-path C:/models/multilingual-e5-large --keys-file Keys.env

opens http://127.0.0.1:8765 in the browser. Only the Python standard library is added to what the
experiments already use (numpy, sentence-transformers, openai); there is nothing new to install.

The answer path is the best configuration of the study: parent-child chunks (search the 90-word
child, read the whole parent article), multilingual-e5-large over the four documents, the
document-aware second stage v2 (src/chunkrag/two_stage.py; when one bylaw is selected, stage 2 may
still add the documents that bylaw explicitly defers to, i.e. the annual threshold decree),
and generation with gpt-oss-120b through the M19 v24 prompt and context assembly (generate.py).
Answer depth = k: Instant 3, Deep 5, Deeper 7 (as in the M19 platform).

Every question, answer, source list, latency and the user's rating are appended to
out/assistant/log.jsonl. `--replay out/answers/e5_question_user.csv` serves the logged answers of
the experiment for gold questions instead of calling the model (offline demo and tests); the window
then says so in its footer.
"""
import argparse
import csv
import json
import os
import re
import threading
import time
import uuid
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .retrieval_eval import load
from .two_stage import two_stage

HERE = os.path.dirname(os.path.abspath(__file__))
DEPTHS = {"instant": (3, "Instant", "فوری"), "deep": (5, "Deep", "عمیق"), "deeper": (7, "Deeper", "عمیق‌تر")}
DOMAINS = {"all": ("همهٔ اسناد", None), "Mali": ("مالی و معاملاتی", {"Mali"}),
           "FM": ("استخدامی هیئت علمی", {"FM"}), "NoFM": ("استخدامی غیر هیئت علمی", {"NoFM"}),
           "Nesab1405": ("بخشنامه‌ها و مصوبات", {"Nesab1405"})}
SHORT = {"Mali": "آیین‌نامهٔ مالی و معاملاتی", "FM": "آیین‌نامهٔ استخدامی هیئت علمی",
         "NoFM": "آیین‌نامهٔ استخدامی غیر هیئت علمی", "Nesab1405": "مصوبهٔ نصاب معاملات ۱۴۰۵"}
NOT_FOUND = "پاسخ در اطلاعات موجود یافت نشد."
# documents that the bylaws themselves defer to: stage 2 may add them even when one bylaw is selected
REFERENCED = {"Nesab1405"}
PREFIX = re.compile(r"^[\s•\-–—*👤🤖]+")
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def source_label(parent, articles):
    """'آیین‌نامهٔ مالی و معاملاتی — ماده ۲' (+ part, appendix) for a parent chunk."""
    a = articles.get(parent["primary"], {})
    chap = a.get("chapter", "")
    art = a.get("article") or parent.get("article", "")
    where = art if not chap.startswith("پیوست") else (chap.split(":")[0] + ("" if art == "مقدمه" else "، " + art))
    if parent.get("parts", 1) > 1:
        where += f" (بخش {parent['part']} از {parent['parts']})"
    return f"{SHORT.get(parent['doc_id'], parent['doc_id'])} — {where}".translate(FA_DIGITS)


class Index:
    """Parent-child index with E5 vectors; questions are encoded on the fly."""

    def __init__(self, chunks_dir, emb_dir, encode):
        import numpy as np
        self.np = np
        self.children = load(os.path.join(chunks_dir, "pc_children.jsonl"))
        self.parents = {p["id"]: p for p in load(os.path.join(chunks_dir, "pc_parents.jsonl"))}
        self.vecs = np.load(os.path.join(emb_dir, "pc_children.npy"))
        with open(os.path.join(emb_dir, "pc_children.ids.json"), encoding="utf-8") as f:
            if json.load(f) != [c["id"] for c in self.children]:
                raise SystemExit("out/emb/pc_children is stale; re-run chunkrag.embed")
        self.encode = encode
        self.units_of = {}
        self.by_doc = {}
        for i, c in enumerate(self.children):
            self.units_of.setdefault(c["parent_id"], []).append(i)
            self.by_doc.setdefault(c["doc_id"], []).append(i)

    def search(self, question, k, docs=None, second_stage=True):
        np = self.np
        qv = self.encode(question)
        sims = self.vecs @ qv
        ranked, seen = [], set()
        for i in np.argsort(-sims, kind="stable"):
            c = self.children[int(i)]
            if docs and c["doc_id"] not in docs:
                continue
            if c["parent_id"] not in seen:
                seen.add(c["parent_id"])
                ranked.append(self.parents[c["parent_id"]])

        allowed = None if not docs else set(docs) | REFERENCED

        def best_in_doc(doc, anchor):
            idx = self.by_doc.get(doc)
            if not idx or (allowed is not None and doc not in allowed):
                return None
            score = self.vecs[idx] @ qv
            if anchor is not None:
                av = self.vecs[self.units_of[anchor["id"]]].mean(axis=0)
                score = score + self.vecs[idx] @ (av / np.linalg.norm(av))
            return self.parents[self.children[idx[int(np.argmax(score))]]["parent_id"]]

        if second_stage:
            final, info = two_stage(ranked, k, question, best_in_doc, protect_anchors=True)
            return final, info["added"]
        return ranked[:k], []


class LiveEngine:
    def __init__(self, a, log=print):
        from . import m19
        from .embed import QUERY, STEncoder
        from .generate import Generator, v24_system_prompt
        from .groq_pool import make_pool
        enc = STEncoder(a.model_path, a.device)
        encode = lambda q: enc.model.encode([QUERY + q], normalize_embeddings=True, convert_to_numpy=True)[0]
        self.index = Index(a.chunks, a.emb, encode)
        helpers, _ = m19.platform_helpers(a.m19)
        adv = m19.load_module(a.m19, m19.ADV_JUDGES, "m19_adv_for_assistant")
        self.gen = Generator(make_pool(a.keys_file, log=log), helpers, v24_system_prompt(a.m19),
                             a.llm, adv._retry_wait, log=log)
        self.second_stage = not a.no_second_stage
        self.mode = "live"

    def ask(self, question, k, depth_name, domain):
        docs = DOMAINS[domain][1]
        chunks, added = self.index.search(question, k, docs, self.second_stage)
        answer, meta, _ = self.gen.answer(question, chunks, depth_name)
        return answer, chunks, added, meta.get("total_tokens"), None


class ReplayEngine:
    """Logged experiment answers (parent-child) for gold questions: offline demo, tests, screenshots."""

    def __init__(self, a):
        self.parents = {p["id"]: p for p in load(os.path.join(a.chunks, "pc_parents.jsonl"))}
        self.rows = {}
        with open(a.replay, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["strategy"] == "parent_child":
                    self.rows[(norm(r["question"]), int(r["k"]))] = r
        self.mode = "replay"

    def ask(self, question, k, depth_name, domain):
        r = self.rows.get((norm(question), k))
        if r is None:
            return ("در حالت بازپخش فقط پرسش‌های مجموعهٔ طلایی پاسخ ثبت‌شده دارند.", [], [], None, 0.0)
        chunks = [self.parents[i] for i in json.loads(r["chunk_ids"]) if i in self.parents]
        return r["answer"], chunks, [], int(r["total_tokens"] or 0), float(r["latency_s"] or 0)


def norm(s):
    return re.sub(r"\s+", " ", s.replace("\u200c", " ")).strip()


class App:
    def __init__(self, engine, articles, log_path):
        self.engine, self.articles, self.log_path = engine, articles, log_path
        self.lock = threading.Lock()
        self.recent = []
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        if os.path.exists(log_path):
            with open(log_path, encoding="utf-8") as f:
                for line in f:
                    r = json.loads(line)
                    if r.get("type") == "answer":
                        self.recent.append(r["question"])
            self.recent = list(dict.fromkeys(reversed(self.recent)))[:6]

    def write(self, rec):
        with self.lock, open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def ask(self, question, depth, domain):
        question = PREFIX.sub("", question).strip()
        k, depth_name, depth_fa = DEPTHS.get(depth, DEPTHS["deep"])
        domain = domain if domain in DOMAINS else "all"
        t0 = time.time()
        answer, chunks, added, tokens, logged = self.engine.ask(question, k, depth_name, domain)
        latency = round(logged if logged is not None else time.time() - t0, 1)
        found = NOT_FOUND not in answer
        seen, sources = set(), []
        for c in chunks:
            lab = source_label(c, self.articles)
            if lab not in seen:
                seen.add(lab)
                sources.append({"label": lab, "uid": c["primary"], "added": c["doc_id"] in added})
        rec = {"type": "answer", "id": uuid.uuid4().hex[:8], "time": datetime.now(timezone.utc).isoformat(),
               "question": question, "depth": depth_name, "k": k, "domain": domain, "answer": answer,
               "found": found, "sources": sources, "chunk_ids": [c["id"] for c in chunks], "latency_s": latency,
               "tokens": tokens, "mode": self.engine.mode}
        self.write(rec)
        with self.lock:
            self.recent = [question] + [q for q in self.recent if q != question][:5]
        return {**rec, "depth_fa": depth_fa, "sources": sources if found else sources[:3]}

    def feedback(self, rid, stars=None, like=None, comment=None):
        self.write({"type": "feedback", "id": rid, "time": datetime.now(timezone.utc).isoformat(),
                    "stars": stars, "like": like, "comment": comment})
        return {"ok": True}


def make_handler(app):
    page = open(os.path.join(HERE, "assistant_ui.html"), encoding="utf-8").read()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                return self.send(200, page, "text/html; charset=utf-8")
            if path == "/api/info":
                return self.send(200, json.dumps({
                    "mode": app.engine.mode, "recent": app.recent,
                    "domains": [{"key": k, "label": v[0]} for k, v in DOMAINS.items()],
                    "depths": [{"key": k, "label": v[2], "k": v[0]} for k, v in DEPTHS.items()]},
                    ensure_ascii=False))
            self.send(404, '{"error":"not found"}')

        def do_POST(self):
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if self.path == "/api/ask":
                    q = (body.get("question") or "").strip()
                    if not q:
                        return self.send(400, '{"error":"empty question"}')
                    out = app.ask(q[:1000], body.get("depth", "deep"), body.get("domain", "all"))
                    return self.send(200, json.dumps(out, ensure_ascii=False))
                if self.path == "/api/feedback":
                    return self.send(200, json.dumps(app.feedback(body.get("id"), body.get("stars"),
                                                                  body.get("like"), body.get("comment"))))
                self.send(404, '{"error":"not found"}')
            except Exception as e:  # shown in the window, never the key
                self.send(500, json.dumps({"error": f"{type(e).__name__}: {str(e)[:200]}"}, ensure_ascii=False))

    return Handler


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model-path", help="local path or HF id of multilingual-e5-large (live mode)")
    ap.add_argument("--keys-file", default="Keys.env")
    ap.add_argument("--m19", default=None, help="clone of M19-RAG-Judge-Benchmark (or env M19_DIR)")
    ap.add_argument("--llm", default="openai/gpt-oss-120b")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--chunks", default="out/chunks")
    ap.add_argument("--emb", default="out/emb")
    ap.add_argument("--articles", default="out/articles.jsonl")
    ap.add_argument("--log", default="out/assistant/log.jsonl")
    ap.add_argument("--no-second-stage", action="store_true")
    ap.add_argument("--replay", help="answers CSV of the experiment: offline demo with logged answers")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    articles = {r["uid"]: r for r in load(a.articles)}
    if a.replay:
        engine = ReplayEngine(a)
    else:
        if not a.model_path:
            raise SystemExit("--model-path is required (or use --replay for the offline demo)")
        print("loading E5 and the index ...")
        engine = LiveEngine(a)
    server = ThreadingHTTPServer((a.host, a.port), make_handler(App(engine, articles, a.log)))
    url = f"http://{a.host}:{a.port}"
    print(f"assistant ready ({engine.mode}): {url}   (Ctrl+C to stop)")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
