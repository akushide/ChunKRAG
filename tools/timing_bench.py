"""Controlled timing benchmark: generation time per chunking strategy, without rate-limit waits.

    set M19_DIR=C:/path/M19-RAG-Judge-Benchmark
    python tools/timing_bench.py run --keys-file Keys.env          # ~100 calls, resumable
    python tools/timing_bench.py report                            # -> reports/timing_bench.md / .json

Design
* 20 answerable gold questions (fixed seed, stratified over the three bylaws) x 5 strategies at k = 5.
* Contexts are the frozen top-5 lists of the experiment (out/retrieval/e5_question_user.jsonl), so the
  only difference between strategies is the chunking. Same generator, prompt and settings (generate.py).
* For each question the five strategies run back to back in a random order (seeded), so a slow or fast
  period of the server does not favour one strategy.
* Calls are sequential, rotate over the keys in Keys.env and pause between calls (--delay), so that no
  call waits for a rate limit.
  Any call that hit a rate limit or a retry is flagged and left out of the clean statistics.
* Recorded per call: wall-clock time, and Groq's own server-side timings returned with the response
  (queue_time, prompt_time, completion_time, total_time), which exclude network and queueing.
"""
import argparse
import csv
import json
import os
import random
import statistics as st
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

STRATS = ["fixed_w100_o20", "fixed_w200_o40", "fixed_w400_o80", "heading", "parent_child"]
LAB = {"fixed_w100_o20": "Fixed-100", "fixed_w200_o40": "Fixed-200", "fixed_w400_o80": "Fixed-400",
       "heading": "Heading", "parent_child": "Parent-child"}
UNANS = "بی‌پاسخ در متن"
FIELDS = ["qid", "bylaw", "strategy", "k", "position", "wall_s", "queue_time", "prompt_time", "completion_time",
          "groq_total_time", "prompt_tokens", "completion_tokens", "generation_calls", "rate_limited", "retries",
          "context_chars", "status", "created_utc"]


def pick_questions(gold, n, seed):
    rng = random.Random(seed)
    out = []
    for b in ("Mali", "FM", "NoFM"):
        qs = [q for q in gold if q["bylaw"] == b and q["type"] != UNANS and q["refs"] and q["id"] != "Mali-Q01"]
        rng.shuffle(qs)
        out += qs[: n // 3 + (1 if b == "Mali" and n % 3 else 0) + (1 if b == "FM" and n % 3 == 2 else 0)]
    return out[:n]


class Spy:
    """Wraps the key pool: keeps the last response and counts rate-limit switches and retries."""

    def __init__(self, pool):
        self.pool, self.last, self.rate_limited, self.retries = pool, None, 0, 0
        self.chat = self
        self.completions = self

    def create(self, **kw):
        r = self.pool.chat.completions.create(**kw)
        self.last = r
        if hasattr(self.pool, "clients") and len(self.pool.clients) > 1:   # round-robin over keys
            self.pool.i = (self.pool.i + 1) % len(self.pool.clients)
        return r

    def log(self, msg):
        if "rate-limited" in msg:
            self.rate_limited += 1
        if "retry" in msg:
            self.retries += 1


def usage_times(resp):
    u = getattr(resp, "usage", None)
    get = lambda k: (getattr(u, k, None) if u is not None else None) or (
        (getattr(u, "model_extra", None) or {}).get(k) if u is not None else None)
    return {k: get(k) for k in ("queue_time", "prompt_time", "completion_time", "total_time")}


def run(a):
    from chunkrag import m19
    from chunkrag.generate import K_DEPTH, Generator, status_of, v24_system_prompt
    from chunkrag.groq_pool import make_pool
    gold = json.load(open(os.path.join(ROOT, a.gold), encoding="utf-8"))
    qs = pick_questions(gold, a.n, a.seed)
    dump = {}
    with open(os.path.join(ROOT, a.retrieval), encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            dump[(r["qid"], r["strategy"])] = r["chunks"][: a.k]
    out = os.path.join(ROOT, a.out)
    done = set()
    if os.path.exists(out):
        with open(out, encoding="utf-8-sig") as f:
            done = {(r["qid"], r["strategy"]) for r in csv.DictReader(f)}
    helpers, _ = m19.platform_helpers(a.m19)
    spy = None
    pool = make_pool(a.keys_file, log=lambda m: spy and spy.log(m))
    spy = Spy(pool)
    gen = Generator(spy, helpers, v24_system_prompt(a.m19), a.model, log=spy.log)
    rng = random.Random(a.seed + 1)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    new = not os.path.exists(out)
    with open(out, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for qi, q in enumerate(qs, 1):
            order = STRATS[:]
            rng.shuffle(order)
            for pos, s in enumerate(order, 1):
                if (q["id"], s) in done:
                    continue
                spy.rate_limited = spy.retries = 0
                t0 = time.perf_counter()
                ans, meta, ctx = gen.answer(q["question_user"], dump[(q["id"], s)], K_DEPTH[a.k])
                wall = time.perf_counter() - t0
                ut = usage_times(spy.last)
                w.writerow({"qid": q["id"], "bylaw": q["bylaw"], "strategy": s, "k": a.k, "position": pos,
                            "wall_s": round(wall, 3), "queue_time": ut["queue_time"], "prompt_time": ut["prompt_time"],
                            "completion_time": ut["completion_time"], "groq_total_time": ut["total_time"],
                            "prompt_tokens": meta["prompt_tokens"], "completion_tokens": meta["completion_tokens"],
                            "generation_calls": meta["generation_calls"], "rate_limited": spy.rate_limited,
                            "retries": spy.retries, "context_chars": ctx,
                            "status": status_of(ans, meta["answer_complete"]),
                            "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
                f.flush()
                flag = "  (rate limit/retry: excluded)" if spy.rate_limited or spy.retries else ""
                print(f"[{qi:2d}/{len(qs)}] {q['id']:9s} {LAB[s]:12s} wall {wall:5.1f}s "
                      f"groq {ut['total_time'] or 0:5.2f}s  {meta['prompt_tokens']}+{meta['completion_tokens']} tok{flag}")
                time.sleep(a.delay)
    print("done ->", a.out)


def report(a):
    rows = list(csv.DictReader(open(os.path.join(ROOT, a.out), encoding="utf-8-sig")))
    clean = [r for r in rows if r["rate_limited"] == "0" and r["retries"] == "0" and r["generation_calls"] == "1"]
    f = lambda r, k: float(r[k]) if r[k] not in ("", "None") else None
    res, L = {}, ["# Controlled timing benchmark (k = 5)", "",
                  f"{len(rows)} calls, {len(clean)} clean (no rate-limit switch, no retry, single generation call). "
                  "Median and interquartile range; server times are Groq's own timings (no network or queueing).", "",
                  "| Strategy | n | Prompt tokens | Completion tokens | Wall time (s) | Groq total (s) | Prompt time (s) | Completion time (s) |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]

    def mq(vals):
        v = sorted(x for x in vals if x is not None)
        if not v:
            return None
        q = lambda p: v[round(p * (len(v) - 1))]
        return {"median": st.median(v), "q1": q(.25), "q3": q(.75), "mean": st.mean(v)}

    fmt = lambda d, n=2: "-" if d is None else f"{d['median']:.{n}f} ({d['q1']:.{n}f}-{d['q3']:.{n}f})"
    for s in STRATS:
        rs = [r for r in clean if r["strategy"] == s]
        d = {k: mq([f(r, k) for r in rs]) for k in ("prompt_tokens", "completion_tokens", "wall_s", "groq_total_time",
                                                   "prompt_time", "completion_time")}
        d["n"] = len(rs)
        res[s] = d
        L.append(f"| {LAB[s]} | {len(rs)} | {fmt(d['prompt_tokens'], 0)} | {fmt(d['completion_tokens'], 0)} | "
                 f"{fmt(d['wall_s'], 1)} | {fmt(d['groq_total_time'])} | {fmt(d['prompt_time'], 3)} | {fmt(d['completion_time'])} |")
    # paired comparison on wall time within question (clean pairs only)
    by_q = {}
    for r in clean:
        by_q.setdefault(r["qid"], {})[r["strategy"]] = f(r, "wall_s")
    L += ["", "Paired difference in wall time, parent-child minus each strategy (median over questions, seconds):", ""]
    for s in STRATS[:4]:
        d = [v["parent_child"] - v[s] for v in by_q.values() if "parent_child" in v and s in v]
        if d:
            L.append(f"- vs {LAB[s]}: {st.median(d):+.1f} s (n = {len(d)})")
            res[s]["paired_pc_minus"] = {"median": st.median(d), "n": len(d)}
    json.dump(res, open(os.path.join(ROOT, "reports", "timing_bench.json"), "w"), indent=1)
    open(os.path.join(ROOT, "reports", "timing_bench.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "report"])
    ap.add_argument("--keys-file", default="Keys.env")
    ap.add_argument("--m19", default=None)
    ap.add_argument("--model", default="openai/gpt-oss-120b")
    ap.add_argument("--gold", default="gold/gold_v2.json")
    ap.add_argument("--retrieval", default="out/retrieval/e5_question_user.jsonl")
    ap.add_argument("--out", default="out/timing/bench_k5.csv")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--seed", type=int, default=20261128)
    ap.add_argument("--delay", type=float, default=8.0, help="seconds between calls (keeps clear of rate limits)")
    a = ap.parse_args()
    (run if a.cmd == "run" else report)(a)


if __name__ == "__main__":
    main()
