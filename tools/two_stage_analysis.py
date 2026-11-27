"""Answer-level analysis of the two-stage retrieval experiment (exploratory; docs/analysis_plan.md,
amendment of 27 Nov).

    python tools/two_stage_analysis.py          # v1 -> reports/two_stage_analysis.md / .json
    python tools/two_stage_analysis.py --v2     # v2 (--protect-anchors) -> reports/two_stage_analysis_v2.*

The two-stage answer set is the one-stage set with the changed cases swapped in (their new answers
and judgments); unchanged cases keep their one-stage answers, which is exactly what a two-stage
system would have produced for them. Shares are calibrated with the 26 Nov pattern rates (same
human labels, no new labelling). Paired differences use a cluster bootstrap over questions that
also resamples the human sample, as in tools/final_analysis.py.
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
from make_human_sample import pattern  # noqa: E402

S = ["fixed_w100_o20", "fixed_w200_o40", "fixed_w400_o80", "heading", "parent_child"]
NAME = {"fixed_w100_o20": "پنجرهٔ ۱۰۰ کلمه‌ای", "fixed_w200_o40": "پنجرهٔ ۲۰۰ کلمه‌ای",
        "fixed_w400_o80": "پنجرهٔ ۴۰۰ کلمه‌ای", "heading": "مبتنی بر عنوان", "parent_child": "والد و فرزند"}
CROSS = {"Mali-Q08", "Mali-Q09", "Mali-Q38", "FM-Q31", "NoFM-Q31", "NoFM-Q35", "NoFM-Q36", "NoFM-Q37"}
UNANS = "بی‌پاسخ در متن"
B = 2000
fa = lambda x: str(x).translate(str.maketrans("0123456789.-", "۰۱۲۳۴۵۶۷۸۹٫−"))
pc = lambda x: fa(f"{100 * x:.1f}") + "٪"
pp = lambda x: fa(f"{100 * x:+.1f}")


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return {r["case_id"].split("|", 1)[1]: r for r in csv.DictReader(f)}


# key = "question_user|strategy|kN|qid" (case id without the retriever)
A1 = read(P("out", "answers", "e5_question_user.csv"))
J1 = {"gpt": read(P("out", "judge", "e5_question_user_llm.csv")),
      "qwen": read(P("out", "judge", "e5_question_user_llm_qwen.csv"))}
V2 = "--v2" in sys.argv     # v2 = --protect-anchors (28 Nov); v1 cases with an identical context are reused
TAG = "2s2" if V2 else "2s"


def finals(path):
    """(qid, strategy, k) -> (changed, final chunk ids) from a two-stage dump."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            o = json.loads(line)
            for k, v in o["chunks_by_k"].items():
                out[f"{o['field']}|{o['strategy']}|k{k}|{o['qid']}"] = (o["two_stage"][k]["changed"], [c["id"] for c in v])
    return out


def judged(tag):
    return (read(P("out", "answers", f"e5_{tag}_question_user.csv")),
            {"gpt": read(P("out", "judge", f"e5_{tag}_question_user_llm.csv")),
             "qwen": read(P("out", "judge", f"e5_{tag}_question_user_llm_qwen.csv"))})


A2c, J2c = judged("2s")
if V2:
    f1, f2 = finals(P("out", "retrieval", "e5_question_user_2s.jsonl")), finals(P("out", "retrieval", "e5_question_user_2s2.jsonl"))
    An, Jn = judged("2s2")
    reuse = {c for c, (ch, ids) in f2.items() if ch and f1[c] == (True, ids)}
    A2c = {c: (A2c[c] if c in reuse else An.get(c)) for c, (ch, _) in f2.items() if ch}
    J2c = {j: {c: (J2c[j][c] if c in reuse else Jn[j].get(c)) for c in A2c} for j in J2c}
    A2c = {c: v for c, v in A2c.items() if v is not None} | {c: None for c in A2c if A2c[c] is None}
missing = [c for c in A2c if A2c[c] is None or any(J2c[j].get(c) is None for j in J2c)]
if missing and "--partial" not in sys.argv:
    raise SystemExit(f"{len(missing)} changed cases are not judged yet by both judges (use --partial to preview)")
CHANGED = [c for c in A2c if c not in missing]
A2 = dict(A1, **{c: A2c[c] for c in CHANGED})
J2 = {j: dict(J1[j], **{c: J2c[j][c] for c in CHANGED}) for j in J1}
G = {q["id"]: q for q in json.load(open(P("gold", "gold_v2.json"), encoding="utf-8"))}
H = list(csv.DictReader(open(P("out", "human", "labels.csv"), encoding="utf-8-sig")))
SETS = {1: (A1, J1), 2: (A2, J2)}


def group(c):
    q = A1[c]["qid"]
    return "unans" if G[q]["type"] == UNANS else ("cross" if q in CROSS else "single")


def pattern_rates(rows):
    out = {}
    for p in "ABCD":
        rs = [r for r in rows if r["stratum"] == p]
        W = sum(float(r["w"]) for r in rs)
        out[p] = {l: sum(float(r["w"]) for r in rs if r["human"] == l) / W for l in "CIE"}
    return out


RATES = pattern_rates(H)


def calibrated(cs, v, rates=RATES):
    A, J = SETS[v]
    tot = collections.Counter()
    for c in cs:
        if A[c]["status"] == "not_found":
            tot["NF"] += 1
            continue
        p = pattern(J["gpt"][c], J["qwen"][c]) or "D"   # a judge_error counts as disagreement
        for l in "CIE":
            tot[l] += rates[p][l]
    return {k: tot[k] / len(cs) for k in ("C", "I", "E", "NF")}


def strict(c, v, j):
    A, J = SETS[v]
    return A[c]["status"] != "not_found" and J[j][c]["llm_ref_verdict"] == "correct"


cases = sorted(A1)
by_q = collections.defaultdict(list)
for c in cases:
    by_q[A1[c]["qid"]].append(c)
rng = random.Random(20261128)
H_by = collections.defaultdict(list)
for r in H:
    H_by[r["stratum"]].append(r)


def boot(grp, sel=lambda c: True):
    qids = sorted({A1[c]["qid"] for c in cases if group(c) == grp})
    pick = lambda qs: [c for q in qs for c in by_q[q] if sel(c)]
    pt = calibrated(pick(qids), 2)["C"] - calibrated(pick(qids), 1)["C"]
    vals = []
    for _ in range(B):
        qs = [rng.choice(qids) for _ in qids]
        hs = [x for p in "ABCD" for x in (rng.choice(H_by[p]) for _ in H_by[p])]
        rates = pattern_rates(hs)
        cs = pick(qs)
        vals.append(calibrated(cs, 2, rates)["C"] - calibrated(cs, 1, rates)["C"])
    vals.sort()
    return pt, vals[int(0.025 * B)], vals[int(0.975 * B)]


R = {"changed": len(CHANGED), "missing": len(missing)}
md = ["# بازیابی دومرحله‌ای — تحلیل پاسخ‌ها (اکتشافی" + ("، نسخهٔ ۲: حفظ چانک ارجاع‌دهنده" if V2 else "، نسخهٔ ۱") + ")", "",
      f"حالت‌های تغییرکرده: {fa(len(CHANGED))} از {fa(len(A2c))}" + (f" (پیش‌نمایش؛ {fa(len(missing))} حالت هنوز داوری نشده)"
                                                                if missing else "") +
      ". حالت‌های بدون تغییر همان پاسخ یک‌مرحله‌ای را نگه می‌دارند. سهم‌ها با نرخ‌های الگوی ۲۶ نوامبر واسنجی شده‌اند.", ""]

grp_name = {"cross": "پرسش‌های بین‌سندی (۸ پرسش، ۱۲۰ حالت)", "single": "پرسش‌های تک‌سندی پاسخ‌دار (۱۰۴ پرسش، ۱۵۶۰ حالت)"}
for g in ("cross", "single"):
    md += [f"## {grp_name[g]}", "",
           "| روش | درست و کامل ۱م | درست و کامل ۲م | خطا ۱م / ۲م | «یافت نشد» ۱م / ۲م | درستی gpt ۱م / ۲م | درستی qwen ۱م / ۲م |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    R[g] = {}
    for s in S + ["all"]:
        cs = [c for c in cases if group(c) == g and (s == "all" or A1[c]["strategy"] == s)]
        a, b = calibrated(cs, 1), calibrated(cs, 2)
        st = {j: [sum(strict(c, v, j) for c in cs) / len(cs) for v in (1, 2)] for j in ("gpt", "qwen")}
        R[g][s] = {"one": a, "two": b, "strict": st}
        md.append(f"| {NAME.get(s, 'همه')} | {pc(a['C'])} | {pc(b['C'])} | {pc(a['E'])} / {pc(b['E'])} | "
                  f"{pc(a['NF'])} / {pc(b['NF'])} | {pc(st['gpt'][0])} / {pc(st['gpt'][1])} | "
                  f"{pc(st['qwen'][0])} / {pc(st['qwen'][1])} |")
    d, lo, hi = boot(g)
    R[g]["diff_all"] = (d, lo, hi)
    md += ["", f"تفاوت دومرحله‌ای منهای یک‌مرحله‌ای در سهم درست و کامل (همهٔ روش‌ها): {pp(d)} واحد درصد "
               f"(از {pp(lo)} تا {pp(hi)})", ""]
    if g == "cross":
        for s in ("heading", "parent_child"):
            d, lo, hi = boot(g, lambda c, s=s: A1[c]["strategy"] == s)
            R[g]["diff_" + s] = (d, lo, hi)
            md.append(f"- {NAME[s]}: {pp(d)} (از {pp(lo)} تا {pp(hi)})")
        md.append("")

cs = [c for c in cases if group(c) == "unans"]
ab = [sum(SETS[v][0][c]["status"] == "not_found" for c in cs) for v in (1, 2)]
R["unans_abstain"] = ab
md += ["## پرسش‌های بی‌پاسخ", "", f"امتناع درست: {fa(ab[0])} از {fa(len(cs))} (یک‌مرحله‌ای) و {fa(ab[1])} از "
       f"{fa(len(cs))} (دومرحله‌ای).", ""]

# transitions among changed cross-document cases
md += ["## گذار حالت‌های بین‌سندیِ تغییرکرده", "", "| یک‌مرحله‌ای → دومرحله‌ای | تعداد |", "| --- | --- |"]
lab = lambda c, v: "یافت نشد" if SETS[v][0][c]["status"] == "not_found" else (
    {"A": "هر دو داور درست", "B": "هر دو خطای واقعی", "C": "هر دو نادرست", "D": "اختلاف داورها"}[
        pattern(SETS[v][1]["gpt"][c], SETS[v][1]["qwen"][c]) or "D"])
tr = collections.Counter((lab(c, 1), lab(c, 2)) for c in CHANGED if group(c) == "cross")
for (x, y), n in tr.most_common():
    md.append(f"| {x} → {y} | {fa(n)} |")
R["cross_transitions"] = {f"{x} -> {y}": n for (x, y), n in tr.items()}
md += ["", "## حالت‌های بین‌سندی که پاسخ داشتند و «یافت نشد» شدند", ""]
for c in sorted(c for c in CHANGED if group(c) == "cross" and A1[c]["status"] != "not_found"
                and A2[c]["status"] == "not_found"):
    md.append(f"- {c}: پاسخ قبلی «{lab(c, 1)}»؛ مراجع قبلی {A1[c]['chunk_refs'][:120]} → جدید {A2[c]['chunk_refs'][:120]}")

os.makedirs(P("reports"), exist_ok=True)
open(P("reports", f"two_stage_analysis{'_v2' if V2 else ''}.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
json.dump(R, open(P("reports", f"two_stage_analysis{'_v2' if V2 else ''}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n".join(md))
