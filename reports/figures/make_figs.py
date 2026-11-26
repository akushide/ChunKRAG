"""Figures for the ChunKRAG stage report (Persian, RTL). Writes figN.html; render with Chrome."""
import os

OUT = os.path.dirname(os.path.abspath(__file__))
FONT = "'DejaVu Sans', sans-serif"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, YEL, RED, GRAY = "#257de0", "#f2a600", "#ec4647", "#b5b5b5"
fa = lambda s: str(s).translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫"))

HEAD = f"""<!DOCTYPE html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><style>
body{{margin:0;background:#fff;font-family:{FONT};color:{INK}}}
.wrap{{width:1000px;padding:24px 28px;box-sizing:border-box}}
h1{{font-size:21px;margin:0 0 4px;font-weight:bold}} .sub{{font-size:14px;color:{INK2};margin:0 0 16px}}
svg text{{font-family:{FONT}}}
.legend{{display:flex;gap:18px;font-size:13px;color:{INK};margin:4px 0 10px;flex-wrap:wrap}}
.legend span{{display:inline-flex;align-items:center;gap:6px}} .sw{{width:14px;height:14px;border-radius:3px;display:inline-block}}
.note{{font-size:12px;color:{INK2};margin-top:8px;line-height:1.7}}
</style></head><body><div class="wrap">"""


def legend(items):
    return '<div class="legend">' + "".join(
        f'<span><i class="sw" style="background:{c}"></i>{t}</span>' for t, c in items) + "</div>"


def save(name, body, h):
    body = body.replace('text-anchor="end"', 'text-anchor="start"')  # the page is RTL: start = right edge
    open(os.path.join(OUT, name + ".html"), "w", encoding="utf-8").write(HEAD + body + "</div></body></html>")
    open(os.path.join(OUT, name + ".size"), "w").write(str(h))


# ------------------------------------------------------------------ fig1: pipeline
def box(x, y, w, h, num, title, lines, fill="#f4f8fd", stroke=BLUE):
    t = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
         f'<circle cx="{x + w - 20}" cy="{y + 22}" r="13" fill="{stroke}"/>'
         f'<text x="{x + w - 20}" y="{y + 27}" text-anchor="middle" font-size="14" fill="#fff" font-weight="bold">{num}</text>'
         f'<text x="{x + w - 42}" y="{y + 28}" text-anchor="end" font-size="15" font-weight="bold" fill="{INK}">{title}</text>')
    for i, ln in enumerate(lines):
        t += f'<text x="{x + w - 16}" y="{y + 54 + i * 20}" text-anchor="end" font-size="12.5" fill="{INK2}">{ln}</text>'
    return t


def arrow(x1, y1, x2, y2, dash=False, color=INK2):
    d = ' stroke-dasharray="5 4"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.8"{d} marker-end="url(#ah)"/>'


W, BW, BH, GAP = 944, 210, 118, 28
xs = [W - 4 - BW - i * (BW + GAP) for i in range(4)]
r1, r2 = 10, 190
svg = f'<svg width="{W}" height="470" viewBox="0 0 {W} 470"><defs><marker id="ah" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{INK2}"/></marker></defs>'
svg += box(xs[0], r1, BW, BH, "۱", "آماده‌سازی داده", ["۳ آیین‌نامه + مصوبهٔ نصاب ۱۴۰۵", "تبدیل تصویر به Markdown", "بازبینی صفحه‌به‌صفحه با PDF"])
svg += box(xs[1], r1, BW, BH, "۲", "چانکینگ", ["۵ روش: پنجرهٔ ۱۰۰ / ۲۰۰ / ۴۰۰", "کلمه‌ای، مبتنی بر عنوان،", "والد و فرزند"])
svg += box(xs[2], r1, BW, BH, "۳", "مجموعهٔ طلایی", ["۱۲۰ پرسش، ۵ نوع", "دو بیان: آیین‌نامه / کاربر", "تأیید متخصص، نسخهٔ ۲"])
svg += box(xs[3], r1, BW, BH, "۴", "ارزیابی بازیابی", ["سه بازیاب: BM25، E5 و ترکیبی", "k = ۳، ۵، ۷", "معیارها: Recall و MRR"])
svg += box(xs[0], r2, BW, BH, "۵", "تولید پاسخ", ["۱۸۰۰ حالت = ۱۲۰ × ۵ × ۳", "مدل gpt-oss-120b روی Groq", "مصرف: ۴٫۹ میلیون توکن"])
svg += box(xs[1], r2, BW, BH, "۶", "داوری", ["دو داور LLM (gpt-oss، qwen)", "NLI و هشدار عددی", "شواهد = متن دیده‌شده"])
svg += box(xs[2], r2, BW, BH, "۷", "بازبینی انسانی", ["۱۴۰ پاسخ کور", "نمونهٔ طبقه‌ای وزن‌دهی‌شده", "سنجش دقت داورها"])
svg += box(xs[3], r2, BW, BH, "✓", "نتیجه", ["برآورد واسنجی‌شده", "درست / ناقص / خطا / یافت نشد", "به تفکیک روش و k"], fill="#eef8ee", stroke="#008a17")
for i in range(3):
    svg += arrow(xs[i] - 2, r1 + BH / 2, xs[i + 1] + BW + 4, r1 + BH / 2)
    svg += arrow(xs[i] - 2, r2 + BH / 2, xs[i + 1] + BW + 4, r2 + BH / 2)
svg += f'<path d="M{xs[3] + BW / 2},{r1 + BH + 2} C{xs[3] + BW / 2},{r1 + BH + 40} {xs[0] + BW / 2},{r2 - 40} {xs[0] + BW / 2},{r2 - 4}" fill="none" stroke="{INK2}" stroke-width="1.8" marker-end="url(#ah)"/>'
# M19 read-only box
my = 372
svg += (f'<rect x="{xs[1]}" y="{my}" width="{2 * BW + GAP}" height="74" rx="10" fill="#fafafa" stroke="{INK2}" stroke-width="1.3" stroke-dasharray="6 4"/>'
        f'<text x="{xs[1] + 2 * BW + GAP - 16}" y="{my + 28}" text-anchor="end" font-size="14.5" font-weight="bold">مخزن M19 (مقالهٔ ESWA)، فقط خواندنی</text>'
        f'<text x="{xs[1] + 2 * BW + GAP - 16}" y="{my + 52}" text-anchor="end" font-size="12.5" fill="{INK2}">پرامپت و منطق تولید پاسخ v24، کد داورها؛ commit 8090931</text>')
svg += arrow(xs[0] + BW / 2, my - 2, xs[0] + BW / 2, r2 + BH + 4, dash=True)
svg += arrow(xs[1] + BW / 2, my - 2, xs[1] + BW / 2, r2 + BH + 4, dash=True)
svg += (f'<text x="{xs[3] + BW}" y="{my + 20}" text-anchor="end" font-size="12" fill="{INK2}">خط‌چین: کدی که فقط خوانده می‌شود</text>'
        f'<text x="{xs[3] + BW}" y="{my + 40}" text-anchor="end" font-size="12" fill="{INK2}">داده‌های آزمایش: برچسب git data-v1.0</text>')
svg += "</svg>"
save("fig1_pipeline", "<h1>فرایند کار ChunKRAG در یک نگاه</h1><p class='sub'>هفت مرحله از سند تا نتیجه؛ همهٔ کد در مخزن akushide/ChunKRAG</p>" + svg, 560)


# ------------------------------------------------------------------ fig2: chunking schematic
W2 = 944
L, R = 40, W2 - 160          # text axis from R (start, right) to L (end, left) - RTL
arts = [("مادهٔ ۴۱", 0.30), ("مادهٔ ۴۲ (با دو تبصره)", 0.45), ("مادهٔ ۴۳", 0.25)]
span = R - L
bounds, x = [], R
for name, f in arts:
    bounds.append((x, x - f * span, name)); x -= f * span
rowy = {"text": 40, "w100": 120, "w200": 190, "w400": 260, "head": 330, "pc": 410}
labels = {"w100": "پنجرهٔ ۱۰۰ کلمه‌ای", "w200": "پنجرهٔ ۲۰۰ کلمه‌ای", "w400": "پنجرهٔ ۴۰۰ کلمه‌ای",
          "head": "مبتنی بر عنوان", "pc": "والد و فرزند"}
svg = f'<svg width="{W2}" height="520" viewBox="0 0 {W2} 520">'
for (a, b, name) in bounds:
    svg += f'<rect x="{b}" y="{rowy["text"]}" width="{a - b - 3}" height="40" rx="5" fill="#eef1f5" stroke="#c9d1db"/>'
    svg += f'<text x="{(a + b) / 2}" y="{rowy["text"] + 25}" text-anchor="middle" font-size="13">{name}</text>'
    svg += f'<line x1="{b - 1.5}" y1="{rowy["text"] - 6}" x2="{b - 1.5}" y2="490" stroke="#9aa5b1" stroke-dasharray="3 4"/>'
svg += f'<text x="{W2 - 8}" y="{rowy["text"] + 25}" text-anchor="end" font-size="13" font-weight="bold">متن آیین‌نامه</text>'
svg += f'<line x1="{R + 1}" y1="{rowy["text"] - 6}" x2="{R + 1}" y2="490" stroke="#9aa5b1" stroke-dasharray="3 4"/>'


def windows(y, n, overlap, color):
    s, w = "", span / n
    step = w * (1 - overlap)
    x, i = R, 0
    while x > L + 4 and i < 40:
        ww = min(w, x - L)
        yy = y + (i % 2) * 14
        s += f'<rect x="{x - ww}" y="{yy}" width="{ww - 2}" height="22" rx="4" fill="{color}" fill-opacity="0.8" stroke="#fff" stroke-width="1.5"/>'
        x -= step; i += 1
    return s


for key, n in (("w100", 12), ("w200", 6), ("w400", 3)):
    svg += f'<text x="{W2 - 8}" y="{rowy[key] + 24}" text-anchor="end" font-size="13" font-weight="bold">{labels[key]}</text>'
    svg += windows(rowy[key], n, 0.2, BLUE)
svg += f'<text x="{W2 - 8}" y="{rowy["head"] + 24}" text-anchor="end" font-size="13" font-weight="bold">{labels["head"]}</text>'
for (a, b, name) in bounds:
    svg += f'<rect x="{b + 1}" y="{rowy["head"] + 4}" width="{a - b - 5}" height="30" rx="5" fill="#00b894" fill-opacity="0.85"/>'
svg += f'<text x="{W2 - 8}" y="{rowy["pc"] + 18}" text-anchor="end" font-size="13" font-weight="bold">{labels["pc"]}</text>'
svg += f'<text x="{W2 - 8}" y="{rowy["pc"] + 38}" text-anchor="end" font-size="11.5" fill="{INK2}">فرزند برای جست‌وجو،</text>'
svg += f'<text x="{W2 - 8}" y="{rowy["pc"] + 54}" text-anchor="end" font-size="11.5" fill="{INK2}">والد برای پاسخ</text>'
for j, (a, b, name) in enumerate(bounds):
    sel = j == 1
    svg += (f'<rect x="{b + 1}" y="{rowy["pc"] - 2}" width="{a - b - 5}" height="62" rx="6" fill="{"#fff6e0" if sel else "none"}" '
            f'stroke="{YEL if sel else "#c9d1db"}" stroke-width="{2 if sel else 1}"/>')
    k = 3 if j != 1 else 4
    cw = (a - b - 16) / k
    for i in range(k):
        cx = a - 6 - (i + 1) * cw
        hit = sel and i == 2
        svg += f'<rect x="{cx + 2}" y="{rowy["pc"] + 8}" width="{cw - 4}" height="18" rx="3" fill="{RED if hit else "#7fb2ec"}"/>'
    if sel:
        svg += f'<text x="{(a + b) / 2}" y="{rowy["pc"] + 48}" text-anchor="middle" font-size="11.5">فرزند یافته‌شده (قرمز) ← کل ماده به مدل می‌رود</text>'
svg += "</svg>"
note = ("<p class='note'>پنجره‌های ثابت مرز ماده‌ها را نمی‌شناسند: پنجرهٔ کوچک ماده را از وسط می‌برد و جملهٔ پاسخ ممکن است در "
        "چانک کناری بماند («خطای خواندن»). روش مبتنی بر عنوان هر ماده را با تبصره‌هایش یک چانک می‌کند. والد و فرزند با تکهٔ "
        "کوچک جست‌وجو می‌کند و ماده کامل را به مدل می‌دهد. تعداد چانک‌ها: ۱۱۲۶، ۵۶۳، ۲۸۲، ۶۹۸، و ۱۴۷۴ فرزند / ۶۳۷ والد.</p>")
save("fig2_chunking", "<h1>پنج روش چانکینگ روی یک تکه از آیین‌نامه</h1><p class='sub'>طرح‌واره؛ متن از راست به چپ</p>" + svg + note, 720)


# ------------------------------------------------------------------ stacked horizontal bars helper
def hbars(rows, cats, colors, width=944, label_w=190, bar_h=34, gap=16, top=10, pct=True, total=None, valfmt=None):
    plot = width - label_w - 20
    h = top + len(rows) * (bar_h + gap) + 34
    s = f'<svg width="{width}" height="{h}" viewBox="0 0 {width} {h}">'
    tot = total or max(sum(v) for _, v in rows)
    for t in range(0, 101, 20) if pct else []:
        gx = width - label_w - plot * t / 100
        s += f'<line x1="{gx}" y1="{top - 4}" x2="{gx}" y2="{h - 28}" stroke="{GRID}"/>'
        s += f'<text x="{gx}" y="{h - 10}" text-anchor="middle" font-size="12" fill="{INK2}">{fa(t)}٪</text>'
    for i, (name, vals) in enumerate(rows):
        y = top + i * (bar_h + gap)
        s += f'<text x="{width - 6}" y="{y + bar_h / 2 + 5}" text-anchor="end" font-size="13.5">{name}</text>'
        x = width - label_w
        for v, c in zip(vals, colors):
            w = plot * v / tot
            if w <= 0:
                continue
            s += f'<rect x="{x - w + 1}" y="{y}" width="{max(w - 2, 0.5)}" height="{bar_h}" rx="3" fill="{c}"/>'
            if w > 26:
                txt = valfmt(v) if valfmt else fa(f"{v:.1f}") + ("٪" if pct else "")
                col = "#fff" if c in (BLUE, RED, "#00b894", "#6a4ce2") else INK
                s += f'<text x="{x - w / 2}" y="{y + bar_h / 2 + 5}" text-anchor="middle" font-size="12.5" fill="{col}">{txt}</text>'
            x -= w
    return s + "</svg>"


NAMES = ["پنجرهٔ ۱۰۰ کلمه‌ای", "پنجرهٔ ۲۰۰ کلمه‌ای", "پنجرهٔ ۴۰۰ کلمه‌ای", "مبتنی بر عنوان", "والد و فرزند"]

# ------------------------------------------------------------------ fig3: main result
data = [(52.4, 23.7, 10.8, 13.1), (59.1, 20.9, 9.5, 10.4), (60.6, 21.3, 9.5, 8.6), (62.6, 21.9, 9.5, 6.0), (63.9, 22.3, 9.6, 4.2)]
cats = [("درست و کامل", BLUE), ("درست ولی ناقص", YEL), ("دارای خطا", RED), ("«یافت نشد»", GRAY)]
body = ("<h1>چانکینگ ساختارمحور پاسخ درست و کامل را حدود ۱۱ واحد درصد بیشتر می‌کند</h1>"
        "<p class='sub'>برآورد واسنجی‌شده با بازبینی انسانی، همهٔ ۱۶۸۰ حالت پاسخ‌دار؛ نرخ خطا در همهٔ روش‌ها حدود ۱۰٪ است و "
        "بهبود از کمتر شدن «یافت نشد» می‌آید</p>" + legend(cats) +
        hbars(list(zip(NAMES, data)), cats, [c for _, c in cats], total=100) +
        "<p class='note'>هر پاسخ بر اساس الگوی حکم دو داور LLM، توزیع حکم انسانی همان الگو را در نمونهٔ کور ۱۴۰تایی می‌گیرد؛ "
        "«یافت نشد» درست حساب نمی‌شود. تفاوت والد و فرزند با پنجرهٔ ۱۰۰ کلمه‌ای: ۱۱٫۶+ واحد درصد (بازهٔ ۹۵٪: ۷٫۱ تا ۱۶٫۴). برآورد پس از بازبینی انسانی به برنامهٔ تحلیل افزوده شد (اصلاحیهٔ ۲۶ نوامبر).</p>")
save("fig3_main_result", body, 470)

# ------------------------------------------------------------------ fig4: judge validation
pat = [("الگوی A: هر دو داور درست", (94.2, 5.8, 0.0)), ("الگوی D: اختلاف دو داور", (93.7, 4.4, 2.0)),
       ("الگوی B: هر دو خطای واقعی", (48.0, 31.5, 20.5)), ("الگوی C: هر دو ناقص", (43.7, 40.8, 15.6))]
cats4 = [("درست و کامل", BLUE), ("درست ولی ناقص", YEL), ("دارای خطا", RED)]
body = ("<h1>حکم correct داورها قابل اعتماد است، حکم incorrect نه</h1>"
        "<p class='sub'>حکم بازبین انسانی بر اساس الگوی حکم دو داور LLM (۱۴۰ پاسخ کور، وزن‌دهی‌شده)</p>" + legend(cats4) +
        hbars(pat, cats4, [c for _, c in cats4], total=100, label_w=250) +
        "<p class='note'>کافی است یکی از دو داور correct بدهد تا پاسخ از نگاه انسان به احتمال ۹۴٪ درست و کامل باشد. نیمی از "
        "حکم‌های incorrect روی پاسخ‌های درست است؛ «خطای واقعی» داورها فقط حدود ۱۸٪ خطای انسانی است، اما هیچ پاسخ خطاداری از "
        "چشم داورها نیفتاده است (۱۰۰٪ و ۹۷٪). کاپای کوهن با حکم انسانی: gpt-oss ۰٫۲۹، qwen ۰٫۳۷.</p>")
save("fig4_judge_validation", body, 440)

# ------------------------------------------------------------------ fig5: retrieval vs reading failures
fail = [(25, 19), (23, 12), (21, 8), (12, 8), (12, 2)]
cats5 = [("خطای بازیابی: مادهٔ مرجع در متن نبود", "#6a4ce2"), ("خطای خواندن: ماده در متن بود، مدل پیدا نکرد", "#ee7fac")]
body = ("<h1>والد و فرزند تقریباً خطای خواندن ندارد</h1>"
        "<p class='sub'>تعداد پاسخ‌های «یافت نشد» به پرسش‌های پاسخ‌دار، از ۳۳۶ حالت هر روش، به تفکیک علت</p>" + legend(cats5) +
        hbars(list(zip(NAMES, fail)), cats5, [c for _, c in cats5], pct=False, total=50,
              valfmt=lambda v: fa(v)) +
        "<p class='note'>پنجرهٔ ۱۰۰ کلمه‌ای ماده را از وسط می‌برد: چانک بازیابی‌شده شناسهٔ ماده را دارد ولی جملهٔ پاسخ را نه (۱۹ مورد). "
        "والد و فرزند کل ماده را به مدل می‌دهد (۲ مورد).</p>")
save("fig5_failures", body, 450)
print("ok")
