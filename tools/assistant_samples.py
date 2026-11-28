"""Run the live assistant on new questions (not in the gold set) and save the real outputs.

    set M19_DIR=C:/path/M19-RAG-Judge-Benchmark
    python tools/assistant_samples.py --model-path C:/models/multilingual-e5-large --keys-file Keys.env

-> reports/assistant_samples.md and .json (question, depth, answer, sources, latency, tokens).
The same pipeline as the window (python -m chunkrag.assistant); answers are written as returned.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from chunkrag.assistant import App, LiveEngine  # noqa: E402
from chunkrag.retrieval_eval import load  # noqa: E402

QUESTIONS = [
    ("all", "deep", "برای خرید یک دستگاه سه میلیارد ریالی در سال ۱۴۰۵ چه تشریفاتی لازم است؟"),
    ("all", "deep", "اگر عضو هیئت علمی فوت کند، کمک‌هزینهٔ فوت به چه کسی پرداخت می‌شود؟"),
    ("all", "deep", "حداکثر سن خدمت برای استاد ممتاز چند سال است؟"),
    ("all", "instant", "سپردهٔ شرکت در مناقصه برای پروژه‌های عمرانی چند درصد است؟"),
    ("all", "deep", "کارمند پیمانی در سال چند روز مرخصی استعلاجی دارد؟"),
    ("all", "deeper", "مأموریت روزانهٔ کارمند به شهر دیگر چگونه حساب و پرداخت می‌شود؟"),
    ("all", "deep", "آیا دانشگاه می‌تواند از استادان بازنشسته برای تدریس استفاده کند؟"),
    ("all", "deep", "وام مسکن کارکنان دانشگاه چقدر است؟"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-path", required=True)
    ap.add_argument("--keys-file", default="Keys.env")
    ap.add_argument("--m19", default=None)
    ap.add_argument("--llm", default="openai/gpt-oss-120b")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--chunks", default="out/chunks")
    ap.add_argument("--emb", default="out/emb")
    ap.add_argument("--no-second-stage", action="store_true")
    ap.add_argument("--out", default="reports/assistant_samples")
    a = ap.parse_args()
    articles = {r["uid"]: r for r in load("out/articles.jsonl")}
    app = App(LiveEngine(a), articles, "out/assistant/samples_log.jsonl")
    res = []
    for domain, depth, q in QUESTIONS:
        r = app.ask(q, depth, domain)
        print(f"{r['latency_s']:>5.1f}s  {q}")
        res.append(r)
    json.dump(res, open(a.out + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    L = ["# Assistant: real outputs on new questions", ""]
    for i, r in enumerate(res, 1):
        L += [f"## {i}. {r['question']}", "", f"depth {r['depth']} (k={r['k']}), {r['latency_s']} s, "
              f"{r['tokens']} tokens", "", r["answer"], "",
              "Sources: " + "؛ ".join(s["label"] + (" (stage 2)" if s["added"] else "") for s in r["sources"]), ""]
    open(a.out + ".md", "w", encoding="utf-8").write("\n".join(L))
    print("->", a.out + ".md")


if __name__ == "__main__":
    main()
