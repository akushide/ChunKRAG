"""Final analysis of the judged answers (docs/analysis_plan.md, with the 26 Nov amendment).

    python tools/final_analysis.py          # -> reports/final_analysis.md, reports/final_analysis.json
"""
import collections
import csv
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
sys.path.insert(0, P("tools"))
from make_human_sample import pattern, MAT  # noqa: E402

S = ["fixed_w100_o20", "fixed_w200_o40", "fixed_w400_o80", "heading", "parent_child"]
NAME = {"fixed_w100_o20": "پنجرهٔ ۱۰۰ کلمه‌ای", "fixed_w200_o40": "پنجرهٔ ۲۰۰ کلمه‌ای",
        "fixed_w400_o80": "پنجرهٔ ۴۰۰ کلمه‌ای", "heading": "مبتنی بر عنوان", "parent_child": "والد و فرزند"}
BYLAW = {"Mali": "مالی", "FM": "هیئت علمی", "NoFM": "غیر هیئت علمی"}
AMBIGUOUS = {"FM-Q01", "FM-Q17", "FM-Q20", "FM-Q21", "FM-Q30", "FM-Q31", "Mali-Q09"}  # reviewer notes, 26 Nov
B = 5000
fa = lambda x: str(x).translate(str.maketrans("0123456789.-", "۰۱۲۳۴۵۶۷۸۹٫−"))


def pc(x):
    return fa(f"{100 * x:.1f}") + "٪"


def ci(lo, hi, sign=False):
    f = (lambda v: fa(f"{100 * v:+.1f}")) if sign else (lambda v: fa(f"{100 * v:.1f}"))
    return f"از {f(lo)} تا {f(hi)}"


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


A = read(P("out", "answers", "e5_question_user.csv"))
J = {"gpt": read(P("out", "judge", "e5_question_user_llm.csv")), "qwen": read(P("out", "judge", "e5_question_user_llm_qwen.csv"))}
G = {q["id"]: q for q in json.load(open(P("gold", "gold_v2.json"), encoding="utf-8"))}
H = list(csv.DictReader(open(P("out", "human", "labels.csv"), encoding="utf-8-sig")))
cases = sorted(A)
answerable = [c for c in cases if G[A[c]["qid"]]["type"] != "بی‌پاسخ در متن"]
unanswerable = [c for c in cases if G[A[c]["qid"]]["type"] == "بی‌پاسخ در متن"]
nf = lambda c: A[c]["status"] == "not_found"


def strict(j, c):
    return (J[j][c]["llm_ref_verdict"] == "correct") and not nf(c)


def material(j, c):
    x = J[j][c]
    return x["llm_ref_verdict"] == "incorrect" and x["llm_ref_error_type"] in MAT and not nf(c)


def pat(c):
    return None if nf(c) else pattern(J["gpt"][c], J["qwen"][c])


# human label distribution per judge pattern, from the weighted human sample
def pattern_rates(rows):
    out = {}
    for p in "ABCD":
        rs = [r for r in rows if r["stratum"] == p]
        W = sum(float(r["w"]) for r in rs)
        out[p] = {l: sum(float(r["w"]) for r in rs if r["human"] == l) / W for l in "CIE"}
    return out


RATES = pattern_rates(H)


def calibrated(cs, rates=RATES):
    """Shares (C, I, E, NF) over cases cs."""
    tot = collections.Counter()
    for c in cs:
        if nf(c):
            tot["NF"] += 1
            continue
        p = pat(c)
        r = rates[p]
        for l in "CIE":
            tot[l] += r[l]
    n = len(cs)
    return {k: tot[k] / n for k in ("C", "I", "E", "NF")}


rng = random.Random(20261127)
by_q = collections.defaultdict(list)
for c in answerable:
    by_q[A[c]["qid"]].append(c)
QIDS = sorted(by_q)
H_by_stratum = collections.defaultdict(list)
for r in H:
    H_by_stratum[r["stratum"]].append(r)


def boot_samples():
    """Yields (question resample, human resample) pairs; reused by every estimate so CIs are coherent."""
    out = []
    for _ in range(B):
        qs = [rng.choice(QIDS) for _ in QIDS]
        hs = [x for p in "ABCD" for x in (rng.choice(H_by_stratum[p]) for _ in H_by_stratum[p])]
        out.append((qs, hs))
    return out


BOOT = boot_samples()


def mean_by_q(fn, strategy, qs, k=None):
    vals = []
    for q in qs:
        cs = [c for c in by_q[q] if A[c]["strategy"] == strategy and (k is None or A[c]["k"] == k)]
        vals.extend(fn(c) for c in cs)
    return sum(vals) / len(vals)


def diff_ci(fn, s1, s2):
    obs = mean_by_q(fn, s1, QIDS) - mean_by_q(fn, s2, QIDS)
    ds = sorted(mean_by_q(fn, s1, qs) - mean_by_q(fn, s2, qs) for qs, _ in BOOT[:2000])
    return obs, ds[int(0.025 * len(ds))], ds[int(0.975 * len(ds))]


def calib_ci(selector, label="C"):
    """Point estimate and CI of a calibrated share for the cases chosen by selector(c)."""
    pt = calibrated([c for c in answerable if selector(c)])[label]
    vals = []
    for qs, hs in BOOT[:1000]:
        rates = pattern_rates(hs)
        cs = [c for q in qs for c in by_q[q] if selector(c)]
        vals.append(calibrated(cs, rates)[label])
    vals.sort()
    return pt, vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals))]


def calib_diff_ci(s1, s2, label="C"):
    f = lambda cs, rates: calibrated(cs, rates)[label]
    sel = lambda s, qs: [c for q in qs for c in by_q[q] if A[c]["strategy"] == s]
    pt = f(sel(s1, QIDS), RATES) - f(sel(s2, QIDS), RATES)
    vals = []
    for qs, hs in BOOT[:1000]:
        rates = pattern_rates(hs)
        vals.append(f(sel(s1, qs), rates) - f(sel(s2, qs), rates))
    vals.sort()
    return pt, vals[25], vals[975]


R = {}
md = ["# ChunKRAG — تحلیل نهایی داوری", "",
      "۱۸۰۰ حالت (۱۲۰ پرسش × ۵ روش × k برابر ۳، ۵، ۷)، هر دو داور کامل. معیارها طبق docs/analysis_plan.md و اصلاحیهٔ ۲۶ "
      f"نوامبر. بازه‌ها ۹۵٪، بوت‌استرپ خوشه‌ای روی {fa(len(QIDS))} پرسش پاسخ‌دار؛ برآوردهای واسنجی‌شده نمونهٔ انسانی را هم "
      "بازنمونه‌گیری می‌کنند.", ""]

# 1 calibrated main result
md += ["## ۱. نتیجهٔ اصلی: برآورد واسنجی‌شده با حکم انسانی", "",
       "| روش | درست و کامل | ناقص | خطا | «یافت نشد» |", "| --- | --- | --- | --- | --- |"]
R["calibrated"] = {}
for s in S:
    sh = calibrated([c for c in answerable if A[c]["strategy"] == s])
    pt, lo, hi = calib_ci(lambda c, s=s: A[c]["strategy"] == s)
    R["calibrated"][s] = dict(sh, C_lo=lo, C_hi=hi)
    md.append(f"| {NAME[s]} | {pc(sh['C'])} ({ci(lo, hi)}) | {pc(sh['I'])} | {pc(sh['E'])} | {pc(sh['NF'])} |")
md += ["", "تفاوت والد و فرزند با هر روش در سهم درست و کامل (واحد درصد):", ""]
R["calibrated_diff"] = {}
for s in S[:-1]:
    d, lo, hi = calib_diff_ci("parent_child", s)
    R["calibrated_diff"][s] = (d, lo, hi)
    md.append(f"- در برابر {NAME[s]}: {fa(f'{100 * d:+.1f}')} ({ci(lo, hi, True)})")
md += ["", "سهم درست و کامل به تفکیک k (واسنجی‌شده):", "", "| روش | k=3 | k=5 | k=7 |", "| --- | --- | --- | --- |"]
R["calibrated_k"] = {}
for s in S:
    row = [calibrated([c for c in answerable if A[c]["strategy"] == s and A[c]["k"] == k])["C"] for k in "357"]
    R["calibrated_k"][s] = row
    md.append(f"| {NAME[s]} | " + " | ".join(pc(v) for v in row) + " |")
md += ["", "سهم درست و کامل به تفکیک آیین‌نامه (واسنجی‌شده):", "",
       "| روش | " + " | ".join(BYLAW.values()) + " |", "| --- | --- | --- | --- |"]
R["calibrated_bylaw"] = {}
for s in S:
    row = [calibrated([c for c in answerable if A[c]["strategy"] == s and A[c]["bylaw"] == b])["C"] for b in BYLAW]
    R["calibrated_bylaw"][s] = row
    md.append(f"| {NAME[s]} | " + " | ".join(pc(v) for v in row) + " |")

# 2 heterogeneity of pattern rates
md += ["", "## ۲. بررسی فرض واسنجی: نرخ «درست و کامل» در هر الگو", "",
       "| الگو | همه | پنجره‌های ثابت | ساختارمحور | مالی | هیئت علمی | غیر هیئت علمی |", "| --- | --- | --- | --- | --- | --- | --- |"]
grp = {"fixed": lambda r: r["strategy"].startswith("fixed"), "struct": lambda r: not r["strategy"].startswith("fixed")}
for p in "ABCD":
    rs = [r for r in H if r["stratum"] == p]

    def share(sub):
        W = sum(float(r["w"]) for r in sub)
        return (sum(float(r["w"]) for r in sub if r["human"] == "C") / W, len(sub)) if sub else (float("nan"), 0)
    cells = [share(rs), share([r for r in rs if grp["fixed"](r)]), share([r for r in rs if grp["struct"](r)])] + \
            [share([r for r in rs if r["bylaw"] == b]) for b in BYLAW]
    md.append(f"| {p} | " + " | ".join(f"{pc(v)} (n={fa(n)})" for v, n in cells) + " |")

# 3 judge-based outcomes
md += ["", "## ۳. معیارهای داور (طبق برنامهٔ ثبت‌شده)", "",
       "| روش | درستی gpt-oss | درستی qwen | خطای واقعی gpt-oss | خطای واقعی qwen | امتیاز gpt / qwen |",
       "| --- | --- | --- | --- | --- | --- |"]
R["judge"] = {}
for s in S:
    cs = [c for c in answerable if A[c]["strategy"] == s]
    vals = {}
    for j in J:
        vals[j] = (sum(strict(j, c) for c in cs) / len(cs), sum(material(j, c) for c in cs) / len(cs),
                   sum(float(J[j][c]["llm_ref_score"]) for c in cs) / len(cs))
    R["judge"][s] = vals
    md.append(f"| {NAME[s]} | {pc(vals['gpt'][0])} | {pc(vals['qwen'][0])} | {pc(vals['gpt'][1])} | {pc(vals['qwen'][1])} | "
              f"{fa(f'{vals['gpt'][2]:.2f}')} / {fa(f'{vals['qwen'][2]:.2f}')} |")
md += ["", "تفاوت والد و فرزند با هر روش در درستی سخت‌گیرانه (واحد درصد):", "",
       "| در برابر | gpt-oss | qwen |", "| --- | --- | --- |"]
R["judge_diff"] = {}
for s in S[:-1]:
    cells = []
    for j in J:
        d, lo, hi = diff_ci(lambda c, j=j: strict(j, c), "parent_child", s)
        R["judge_diff"][(j + "|" + s)] = (d, lo, hi)
        cells.append(f"{fa(f'{100 * d:+.1f}')} ({ci(lo, hi, True)})")
    md.append(f"| {NAME[s]} | " + " | ".join(cells) + " |")
md += ["", "درستی سخت‌گیرانه به تفکیک k (gpt-oss / qwen، همهٔ روش‌ها): " +
       "؛ ".join(f"k={fa(k)}: {pc(sum(strict('gpt', c) for c in answerable if A[c]['k'] == k) / sum(1 for c in answerable if A[c]['k'] == k))} / "
                 f"{pc(sum(strict('qwen', c) for c in answerable if A[c]['k'] == k) / sum(1 for c in answerable if A[c]['k'] == k))}"
                 for k in "357")]

# 4 agreement
pairs = [(J["gpt"][c]["llm_ref_verdict"], J["qwen"][c]["llm_ref_verdict"]) for c in cases]
po = sum(a == b for a, b in pairs) / len(pairs)
p1 = sum(a == "correct" for a, _ in pairs) / len(pairs); p2 = sum(b == "correct" for _, b in pairs) / len(pairs)
pe = p1 * p2 + (1 - p1) * (1 - p2)
kappa = (po - pe) / (1 - pe)
R["agreement"] = (po, kappa)
md += ["", "## ۴. توافق دو داور", "", f"حکم مرجع دو داور در {pc(po)} از ۱۸۰۰ حالت یکی است؛ کاپای کوهن {fa(f'{kappa:.2f}')}."]

# 5 unanswerable
md += ["", "## ۵. امتناع در پرسش‌های بی‌پاسخ (۸ پرسش، ۲۴ حالت برای هر روش)", "",
       "| روش | امتناع درست |", "| --- | --- |"]
for s in S:
    cs = [c for c in unanswerable if A[c]["strategy"] == s]
    md.append(f"| {NAME[s]} | {fa(sum(nf(c) for c in cs))} از {fa(len(cs))} |")

# 6 sensitivity
md += ["", f"## ۶. تحلیل حساسیت: بدون {fa(len(AMBIGUOUS))} پرسش مبهم ({'، '.join(sorted(AMBIGUOUS))})", "",
       "| روش | درست و کامل (همه) | درست و کامل (بدون مبهم) |", "| --- | --- | --- |"]
for s in S:
    a = calibrated([c for c in answerable if A[c]["strategy"] == s])["C"]
    b = calibrated([c for c in answerable if A[c]["strategy"] == s and A[c]["qid"] not in AMBIGUOUS])["C"]
    md.append(f"| {NAME[s]} | {pc(a)} | {pc(b)} |")

# 7 by type
types = sorted({G[A[c]["qid"]]["type"] for c in answerable})
md += ["", "## ۷. سهم درست و کامل به تفکیک نوع پرسش (واسنجی‌شده، توصیفی)", "",
       "| روش | " + " | ".join(types) + " |", "| --- | " + " | ".join("---" for _ in types) + " |"]
for s in S:
    md.append(f"| {NAME[s]} | " + " | ".join(
        pc(calibrated([c for c in answerable if A[c]["strategy"] == s and G[A[c]["qid"]]["type"] == t])["C"]) for t in types) + " |")

open(P("reports", "final_analysis.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
json.dump({k: v for k, v in R.items() if k != "judge_diff"} | {"judge_diff": {k: v for k, v in R["judge_diff"].items()}},
          open(P("reports", "final_analysis.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n".join(md))
