"""Submission copies of the paper figures (174 mm wide, sans-serif) for Springer AI & Law.
Generated from make_paper_figs.py by tools/build_submission.py; do not edit by hand.
 Numbers are read from reports/*.json.

    python reports/figures/paper/make_paper_figs.py
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(SRC, "..", "..", ".."))
HERE = os.path.join(ROOT, "reports", "figures", "submission")
os.makedirs(HERE, exist_ok=True)
J = lambda name: json.load(open(os.path.join(ROOT, "reports", name), encoding="utf-8"))
FA, TS, TS2 = J("final_analysis.json"), J("two_stage_analysis.json"), J("two_stage_analysis_v2.json")

S = ["fixed_w100_o20", "fixed_w200_o40", "fixed_w400_o80", "heading", "parent_child"]
LAB = {"fixed_w100_o20": "Fixed-100", "fixed_w200_o40": "Fixed-200", "fixed_w400_o80": "Fixed-400",
       "heading": "Heading", "parent_child": "Parent-child"}
# categorical slots in validated order; fixed windows also dashed (secondary encoding)
COL = {"parent_child": "#257de0", "heading": "#f47230", "fixed_w400_o80": "#00b894",
       "fixed_w200_o40": "#f2a600", "fixed_w100_o20": "#ee7fac"}
DASH = {s: (0, (4, 2)) if s.startswith("fixed") else "solid" for s in S}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
OUT_C, OUT_I, OUT_E, OUT_NF = "#257de0", "#f2a600", "#ec4647", "#c4c4c4"

plt.rcParams.update({"font.family": "Liberation Sans", "pdf.fonttype": 42, "ps.fonttype": 42, "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": False, "legend.frameon": False})


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(HERE, f"{name}.{ext}"), dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def grid_x(ax):
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- Fig 1: pipeline
def box(ax, x, y, w, h, title, lines, fc="#f4f8fd", ec="#257de0", dashed=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.02", fc=fc, ec=ec, lw=1.2,
                                ls=(0, (4, 3)) if dashed else "solid"))
    ax.text(x + 0.012, y + h - 0.035, title, fontsize=7.8, fontweight="bold", va="top", color=INK)
    for i, ln in enumerate(lines):
        ax.text(x + 0.012, y + h - 0.085 - i * 0.042, ln, fontsize=7.2, va="top", color=INK2)


def arrow(ax, a, b, dashed=False, rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=10, color=INK2, lw=1.1,
                                 ls=(0, (3, 2)) if dashed else "solid", connectionstyle=f"arc3,rad={rad}"))


fig, ax = plt.subplots(figsize=(6.85, 4.6))
ax.set_xlim(-0.005, 1.0)
ax.set_ylim(0, 1)
ax.axis("off")
w, h, g = 0.22, 0.27, 0.03
xs = [0.01 + i * (w + g) for i in range(4)]
y1, y2 = 0.69, 0.33
box(ax, xs[0], y1, w, h, "1  Corpus", ["3 bylaws + 2026 decree", "scanned PDF \u2192 text", "checked page by page", "595 articles"])
box(ax, xs[1], y1, w, h, "2  Chunking", ["fixed 100/200/400 words", "heading (one article)", "parent-child (search", "child, read parent)"])
box(ax, xs[2], y1, w, h, "3  Gold set", ["120 questions, 5 types", "article-grounded answers", "regulatory and", "everyday phrasing"])
box(ax, xs[3], y1, w, h, "4  Retrieval", ["multilingual-e5-large", "k = 3, 5, 7", "top-k frozen per case"])
box(ax, xs[3], y2, w, h, "5  Generation", ["gpt-oss-120b, T = 0.2", "context \u2264 10,500 char.", "answer or \u201cnot found\u201d", "1,800 cases"])
box(ax, xs[2], y2, w, h, "6  LLM judges", ["gpt-oss-120b and Qwen", "reference + evidence", "verdicts on the exact", "context seen"])
box(ax, xs[1], y2, w, h, "7  Human validation", ["140 blinded answers", "strata: strategy \u00d7", "judge pattern", "labels C / I / E"])
box(ax, xs[0], y2, w, h, "8  Calibrated estimate", ["judge pattern \u2192 human", "label distribution", "two-stage cluster", "bootstrap CIs"], fc="#eef8ee", ec="#008a17")
for i in range(3):
    arrow(ax, (xs[i] + w, y1 + h / 2), (xs[i + 1], y1 + h / 2))
    arrow(ax, (xs[3 - i], y2 + h / 2), (xs[2 - i] + w, y2 + h / 2))
arrow(ax, (xs[3] + w / 2, y1), (xs[3] + w / 2, y2 + h))
box(ax, xs[2], 0.02, 2 * w + g, 0.21, "Exploratory stage 2: document-aware retrieval",
    ["adds the best chunk of another document named in", "a stage-1 chunk or the question; k stays fixed"],
    fc="#fff6e8", ec="#f47230", dashed=True)
arrow(ax, (xs[3] + w / 2, 0.23), (xs[3] + w / 2, y2), dashed=True)
save(fig, "fig1_pipeline")

# ---------------------------------------------------------------- Fig 2: chunking schematic
fig, ax = plt.subplots(figsize=(6.85, 3.3))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.axis("off")
L, R = 0.2, 0.99
arts = [("Article 41", 0.30), ("Article 42 (two notes)", 0.45), ("Article 43", 0.25)]
bounds, x = [], L
for nm, f in arts:
    bounds.append((x, x + f * (R - L), nm))
    x += f * (R - L)
rows = {"text": 0.88, "f100": 0.72, "f200": 0.59, "f400": 0.46, "head": 0.32, "pc": 0.13}
names = {"text": "Bylaw text", "f100": "Fixed-100", "f200": "Fixed-200", "f400": "Fixed-400", "head": "Heading", "pc": "Parent-child"}
for k, yy in rows.items():
    ax.text(0.005, yy + 0.03, names[k], fontsize=8.5, fontweight="bold", va="center", color=INK)
for a, b, nm in bounds:
    ax.add_patch(Rectangle((a + 0.002, rows["text"]), b - a - 0.004, 0.07, fc="#eef1f5", ec="#c9d1db"))
    ax.text((a + b) / 2, rows["text"] + 0.035, nm, ha="center", va="center", fontsize=8)
    ax.plot([b, b], [0.04, 0.97], color="#9aa5b1", lw=0.7, ls=(0, (2, 3)))
ax.plot([L, L], [0.04, 0.97], color="#9aa5b1", lw=0.7, ls=(0, (2, 3)))
for key, n in (("f100", 12), ("f200", 6), ("f400", 3)):
    wd = (R - L) / n
    step, xx, i = wd * 0.8, L, 0
    while xx < R - 0.005:
        ww = min(wd, R - xx)
        ax.add_patch(Rectangle((xx + 0.002, rows[key] + (i % 2) * 0.035), ww - 0.004, 0.04, fc="#84b9f3", ec="white", lw=1))
        xx += step
        i += 1
for a, b, nm in bounds:
    ax.add_patch(Rectangle((a + 0.004, rows["head"] + 0.005), b - a - 0.008, 0.055, fc="#00b894", ec="white"))
for j, (a, b, nm) in enumerate(bounds):
    sel = j == 1
    ax.add_patch(Rectangle((a + 0.004, rows["pc"] - 0.035), b - a - 0.008, 0.145, fc="#fff6e0" if sel else "none",
                           ec="#f2a600" if sel else "#c9d1db", lw=1.4 if sel else 0.8))
    kk = 4 if sel else 3
    cw = (b - a - 0.02) / kk
    for i in range(kk):
        ax.add_patch(Rectangle((a + 0.01 + i * cw, rows["pc"] + 0.055), cw - 0.006, 0.035,
                               fc="#ec4647" if sel and i == 2 else "#84b9f3", ec="none"))
    if sel:
        ax.text((a + b) / 2, rows["pc"] + 0.0, "matched child (red) → whole article read", ha="center", fontsize=7, color=INK)
ax.text(0.005, rows["pc"] - 0.01, "search child,\nread parent", fontsize=7, color=INK2, va="top")
save(fig, "fig2_chunking")

# ---------------------------------------------------------------- Fig 3: main result (stacked bars)
fig, ax = plt.subplots(figsize=(6.85, 2.7))
cal = FA["calibrated"]
for i, s in enumerate(S[::-1]):
    c = cal[s]
    left = 0
    for key, col in (("C", OUT_C), ("I", OUT_I), ("E", OUT_E), ("NF", OUT_NF)):
        v = 100 * c[key]
        ax.barh(i, v, left=left, color=col, height=0.62, edgecolor="white", linewidth=1.5)
        if v > 5:
            ax.text(left + v / 2, i, f"{v:.1f}", ha="center", va="center", fontsize=7.8,
                    color="white" if key in ("C", "E") else INK)
        left += v
    ax.text(101.5, i, f"{100 * c['C']:.1f}% ({100 * c['C_lo']:.1f}–{100 * c['C_hi']:.1f})", va="center", fontsize=7.8, color=INK)
ax.set_yticks(range(5), [LAB[s] for s in S[::-1]])
ax.set_xlim(0, 100)
ax.set_xlabel("Share of answerable-question cases (%)")
ax.text(101.5, 4.62, "Fully correct (95% CI)", fontsize=7.8, fontweight="bold", color=INK, va="bottom")
ax.legend(handles=[Rectangle((0, 0), 1, 1, color=c) for c in (OUT_C, OUT_I, OUT_E, OUT_NF)],
          labels=["Fully correct", "Incomplete", "Error", "Not found"], ncol=4, loc="lower left",
          bbox_to_anchor=(0, 1.0), fontsize=8, handlelength=1.2)
ax.spines["left"].set_visible(False)
ax.tick_params(axis="y", length=0)
save(fig, "fig3_main_result")

# ---------------------------------------------------------------- Fig 4: forest plot of the contrasts
fig, ax = plt.subplots(figsize=(6.85, 2.9))
est = [("Calibrated (main)", "#191919", "o", lambda s: FA["calibrated_diff"][s]),
       ("gpt-oss judge, strict", "#257de0", "s", lambda s: FA["judge_diff"][f"gpt|{s}"]),
       ("Qwen judge, strict", "#f47230", "D", lambda s: FA["judge_diff"][f"qwen|{s}"])]
others = S[:4]
for i, s in enumerate(others[::-1]):
    for j, (nm, col, mk, f) in enumerate(est):
        d, lo, hi = f(s)
        y = i + (1 - j) * 0.22
        ax.plot([100 * lo, 100 * hi], [y, y], color=col, lw=1.6)
        ax.plot(100 * d, y, marker=mk, color=col, ms=5.5 if j == 0 else 4.5, ls="none", label=nm if i == 0 else None)
ax.axvline(0, color=INK2, lw=0.9)
ax.set_yticks(range(4), [f"vs {LAB[s]}" for s in others[::-1]])
ax.set_xlabel("Parent-child minus strategy, fully / strictly correct (percentage points, 95% CI)")
grid_x(ax)
ax.spines["left"].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.legend(loc="lower right", fontsize=8)
save(fig, "fig4_contrasts")

# ---------------------------------------------------------------- Fig 5: k and bylaw
fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.85, 3.0), gridspec_kw={"width_ratios": [1, 1.25]})
ks = [3, 5, 7]
ends = []
for s in S:
    v = [100 * x for x in FA["calibrated_k"][s]]
    a1.plot(ks, v, color=COL[s], ls=DASH[s], lw=2, marker="o", ms=4)
    ends.append([v[-1], s])
ends.sort()
for i in range(1, len(ends)):                       # keep direct labels apart
    ends[i][0] = max(ends[i][0], ends[i - 1][0] + 1.6)
for y, s in ends:
    a1.text(7.15, y, LAB[s], color=INK, fontsize=7.5, va="center")
a1.set_xticks(ks, ["k = 3", "k = 5", "k = 7"])
a1.set_xlim(2.7, 8.6)
a1.set_ylabel("Fully correct, calibrated (%)")
a1.set_title("(a) By number of retrieved chunks", fontsize=9, loc="left")
a1.yaxis.grid(True, color=GRID, lw=0.8)
a1.set_axisbelow(True)
byl = ["Mali", "FM", "NoFM"]
bw = 0.15
for j, s in enumerate(S):
    v = [100 * x for x in FA["calibrated_bylaw"][s]]
    a2.bar([i + (j - 2) * bw for i in range(3)], v, width=bw - 0.02, color=COL[s], label=LAB[s],
           hatch="////" if s.startswith("fixed") else None, edgecolor="white", linewidth=0.5)
a2.set_xticks(range(3), ["Financial (Mali)", "Faculty (FM)", "Non-faculty (NoFM)"])
a2.set_ylim(0, 85)
a2.set_title("(b) By bylaw", fontsize=9, loc="left")
a2.yaxis.grid(True, color=GRID, lw=0.8)
a2.set_axisbelow(True)
fig.tight_layout()
fig.legend(*a2.get_legend_handles_labels(), ncol=5, fontsize=7.8, loc="lower center", bbox_to_anchor=(0.5, -0.06),
           handlelength=1.4)
save(fig, "fig5_k_bylaw")

# ---------------------------------------------------------------- Fig 6: two-stage, cross-document questions
fig, ax = plt.subplots(figsize=(6.85, 2.9))
vers = [("One-stage", "#c4c4c4", lambda s: TS["cross"][s]["one"]["C"]),
        ("Two-stage v1", "#84b9f3", lambda s: TS["cross"][s]["two"]["C"]),
        ("Two-stage v2", "#1757ac", lambda s: TS2["cross"][s]["two"]["C"])]
for i, s in enumerate(S[::-1]):
    for j, (nm, col, f) in enumerate(vers):
        v = 100 * f(s)
        y = i + (1 - j) * 0.26
        ax.barh(y, v, height=0.24, color=col, label=nm if i == 0 else None, edgecolor="white", linewidth=0.8)
        ax.text(v + 0.8, y, f"{v:.1f}", va="center", fontsize=7.3, color=INK)
ax.set_yticks(range(5), [LAB[s] for s in S[::-1]])
ax.set_xlim(0, 80)
ax.set_xlabel("Fully correct on cross-document questions, calibrated (%)")
grid_x(ax)
ax.spines["left"].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, fontsize=8)
save(fig, "fig6_two_stage")
print("ok")

# ---------------------------------------------------------------- Fig 8: accuracy vs token cost
TC = J("token_cost.json")
fig, ax = plt.subplots(figsize=(6.85, 3.6))
for s in S:
    xs = [TC[f"{s}|{k}"]["total"] for k in (3, 5, 7)]
    ys = [100 * TC[f"{s}|{k}"]["C"] for k in (3, 5, 7)]
    ax.plot(xs, ys, color=COL[s], ls=DASH[s], lw=1.8, marker="o", ms=5, label=LAB[s])
    for x, y, k in zip(xs, ys, (3, 5, 7)):
        ax.annotate(f"k={k}", (x, y), textcoords="offset points", xytext=(5, -10 if s == "fixed_w400_o80" and k == 7 else 4),
                    fontsize=7, color=INK2)
ax.set_xlabel("Mean tokens per answer (prompt + completion)")
ax.set_ylabel("Fully correct, calibrated (%)")
ax.xaxis.grid(True, color=GRID, lw=0.8)
ax.yaxis.grid(True, color=GRID, lw=0.8)
ax.set_axisbelow(True)
ax.legend(fontsize=7.8, loc="lower right", handlelength=2.2)
save(fig, "fig8_token_cost")
