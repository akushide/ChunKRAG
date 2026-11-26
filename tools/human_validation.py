"""Compare the human review of the blinded sample with the two LLM judges.

    python tools/human_validation.py out/human/review_H001-H140_filled.xlsx

Weights: each sampled case stands for the cases of its stratum (bylaw group x strategy x judge
pattern) among the cases both judges have scored now, answerable questions, answer given. Writes
out/human/labels.csv and reports/human_validation.md.
"""
import collections
import csv
import json
import os
import random
import sys

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from make_human_sample import pattern, MAT, STRATS  # noqa: E402

HUMAN = {"درست و کامل": "C", "درست ولی ناقص": "I", "دارای خطا": "E", "نامرتبط": "E"}
NAMES = {"fixed_w100_o20": "پنجرهٔ ۱۰۰ کلمه‌ای", "fixed_w200_o40": "پنجرهٔ ۲۰۰ کلمه‌ای",
         "fixed_w400_o80": "پنجرهٔ ۴۰۰ کلمه‌ای", "heading": "مبتنی بر عنوان", "parent_child": "والد و فرزند"}
BYLAW = {"Mali": "مالی", "FM": "هیئت علمی", "NoFM": "غیر هیئت علمی"}


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


def group(qid):  # the two sampling batches: Mali+FM (H001-H100) and NoFM (H101-H140)
    return "NoFM" if qid.startswith("NoFM") else "MaliFM"


def pct(x):
    return f"{100 * x:.1f}٪".replace(".", "٫")


def main(xlsx):
    ws = openpyxl.load_workbook(xlsx)["نمونه‌ها"]
    human = {r[0]: r for r in ws.iter_rows(min_row=2, values_only=True) if r[0]}
    key = {r["sample_id"]: r for r in csv.DictReader(open(P("out", "human", "sample_key.csv"), encoding="utf-8-sig"))}
    ans = read(P("out", "answers", "e5_question_user.csv"))
    gpt, qw = read(P("out", "judge", "e5_question_user_llm.csv")), read(P("out", "judge", "e5_question_user_llm_qwen.csv"))
    gold = {q["id"]: q for q in json.load(open(P("gold", "gold_v2.json"), encoding="utf-8"))}

    pop = collections.Counter()
    for c in gpt:
        if c not in qw:
            continue
        a = ans[c]
        if gold[a["qid"]]["type"] == "بی‌پاسخ در متن" or a["status"] == "not_found":
            continue
        p = pattern(gpt[c], qw[c])
        if p:
            pop[(group(a["qid"]), a["strategy"], p)] += 1

    rows = []
    for sid, k in key.items():
        h = human[sid]
        if h[1] not in HUMAN:
            raise SystemExit(f"{sid}: no reviewer verdict")
        rows.append(dict(sid=sid, qid=k["qid"], bylaw=k["qid"].split("-")[0], strategy=k["strategy"], k=k["k"],
                         stratum=k["stratum"], grp=group(k["qid"]), human=HUMAN[h[1]], human_label=h[1],
                         human_error=h[2] or "", note=h[7] or "", gpt=k["gpt_verdict"], gpt_error=k["gpt_error"],
                         qwen=k["qwen_verdict"], qwen_error=k["qwen_error"]))
    n_in = collections.Counter((r["grp"], r["strategy"], r["stratum"]) for r in rows)
    for r in rows:
        r["w"] = pop[(r["grp"], r["strategy"], r["stratum"])] / n_in[(r["grp"], r["strategy"], r["stratum"])]

    with open(P("out", "human", "labels.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    def share(rs, lab):
        W = sum(r["w"] for r in rs)
        return sum(r["w"] for r in rs if r["human"] == lab) / W

    def boot(rs, lab, n=5000, seed=7):
        rng = random.Random(seed)
        byq = collections.defaultdict(list)
        for r in rs:
            byq[r["qid"]].append(r)
        qs = list(byq)
        vals = []
        for _ in range(n):
            pick = [x for _ in qs for x in byq[rng.choice(qs)]]
            vals.append(share(pick, lab))
        vals.sort()
        return vals[int(0.025 * n)], vals[int(0.975 * n)]

    out = ["# بازبینی انسانی داوری — نتایج", "",
           f"{len(rows)} پاسخ (۵۲ مالی، ۴۸ هیئت علمی، ۴۰ غیر هیئت علمی)، کور نسبت به روش، k و حکم داورها. "
           "درصدها با اندازهٔ هر طبقه در جمعیت (پاسخ‌های داده‌شده به پرسش‌های پاسخ‌دار که هر دو داور داوری کرده‌اند) "
           "وزن‌دهی شده‌اند؛ بازه‌ها بوت‌استرپ خوشه‌ای روی پرسش‌ها (۹۵٪).", "",
           "## حکم انسانی", "", "| گروه | n | درست و کامل | ناقص | دارای خطا |", "| --- | --- | --- | --- | --- |"]
    for name, rs in [("همه", rows)] + [(BYLAW[b], [r for r in rows if r["bylaw"] == b]) for b in BYLAW] + \
            [(NAMES[s], [r for r in rows if r["strategy"] == s]) for s in STRATS]:
        lo, hi = boot(rs, "C")
        out.append(f"| {name} | {len(rs)} | {pct(share(rs, 'C'))} ({pct(lo)} تا {pct(hi)}) | {pct(share(rs, 'I'))} | "
                   f"{pct(share(rs, 'E'))} |")

    out += ["", "## دقت داورها در برابر حکم انسانی", "",
            "| معیار | gpt-oss | qwen |", "| --- | --- | --- |"]

    def judge_stats(v, e):
        W = sum(r["w"] for r in rows)
        acc = sum(r["w"] * ((r[v] == "correct") == (r["human"] == "C")) for r in rows) / W
        cor = [r for r in rows if r[v] == "correct"]
        inc = [r for r in rows if r[v] == "incorrect"]
        mat = [r for r in rows if r[v] == "incorrect" and r[e] in MAT]
        ppv = sum(r["w"] for r in cor if r["human"] == "C") / sum(r["w"] for r in cor)
        fneg = sum(r["w"] for r in inc if r["human"] == "C") / sum(r["w"] for r in inc)
        mat_ok = sum(r["w"] for r in mat if r["human"] == "E") / sum(r["w"] for r in mat)
        err = [r for r in rows if r["human"] == "E"]
        recall_err = sum(r["w"] for r in err if r[v] == "incorrect") / sum(r["w"] for r in err)
        pairs = [(r[v] == "correct", r["human"] == "C") for r in rows]
        po = sum(a == b for a, b in pairs) / len(pairs)
        pa = sum(a for a, _ in pairs) / len(pairs); pb = sum(b for _, b in pairs) / len(pairs)
        pe = pa * pb + (1 - pa) * (1 - pb)
        return acc, ppv, fneg, mat_ok, recall_err, (po - pe) / (1 - pe)

    g, q = judge_stats("gpt", "gpt_error"), judge_stats("qwen", "qwen_error")
    labels = ["توافق با حکم انسانی (درست و کامل یا نه)، وزن‌دهی‌شده",
              "حکم correct داور که انسان هم درست و کامل دانست",
              "حکم incorrect داور که انسان درست و کامل دانست",
              "«خطای واقعی» داور که انسان هم خطا دانست",
              "پاسخ‌های خطادار (نظر انسان) که داور incorrect داد"]
    for i, lab in enumerate(labels):
        out.append(f"| {lab} | {pct(g[i])} | {pct(q[i])} |")
    out.append(f"| کاپای کوهن (بی‌وزن) | {g[5]:.2f} | {q[5]:.2f} |".replace(".", "٫"))
    out += ["", "## نوع خطا در حکم انسانی (دارای خطا)", ""]
    for t, n in collections.Counter(r["human_error"] or "بی‌نوع" for r in rows if r["human"] == "E").most_common():
        out.append(f"- {t}: {n}")
    os.makedirs(P("reports"), exist_ok=True)
    open(P("reports", "human_validation.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1])
