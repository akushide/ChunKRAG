import json, sys
sys.argv = ["x"]
from make_figs import legend, save, fa, INK, INK2, GRID, BLUE, YEL, GRAY
R1 = json.load(open("/home/claude/chunkrag/reports/two_stage_analysis.json", encoding="utf-8"))
R2 = json.load(open("/home/claude/chunkrag/reports/two_stage_analysis_v2.json", encoding="utf-8"))
S = ["fixed_w100_o20", "fixed_w200_o40", "fixed_w400_o80", "heading", "parent_child"]
NAME = ["پنجرهٔ ۱۰۰ کلمه‌ای", "پنجرهٔ ۲۰۰ کلمه‌ای", "پنجرهٔ ۴۰۰ کلمه‌ای", "مبتنی بر عنوان", "والد و فرزند"]
cols = [("یک‌مرحله‌ای", GRAY), ("دومرحله‌ای نسخهٔ ۱", "#7fb2ec"), ("دومرحله‌ای نسخهٔ ۲", BLUE)]
W, LW, BH, G = 944, 190, 20, 3
plot = W - LW - 70
y, svg = 10, ""
for t in range(0, 81, 20):
    x = W - LW - plot * t / 80
    svg += f'<line x1="{x}" y1="0" x2="{x}" y2="{5 * (3 * (BH + G) + 22) + 6}" stroke="{GRID}"/>'
    svg += f'<text x="{x}" y="{5 * (3 * (BH + G) + 22) + 24}" text-anchor="middle" font-size="12" fill="{INK2}">{fa(t)}٪</text>'
for s, nm in zip(S, NAME):
    vals = [R1["cross"][s]["one"]["C"], R1["cross"][s]["two"]["C"], R2["cross"][s]["two"]["C"]]
    svg += f'<text x="{W - 6}" y="{y + 1.5 * (BH + G) + 5}" text-anchor="end" font-size="13.5" font-weight="bold">{nm}</text>'
    for i, ((lab, c), v) in enumerate(zip(cols, vals)):
        w = plot * v * 100 / 80
        yy = y + i * (BH + G)
        svg += f'<rect x="{W - LW - w}" y="{yy}" width="{w}" height="{BH}" rx="4" fill="{c}"/>'
        svg += f'<text x="{W - LW - w - 6}" y="{yy + 15}" text-anchor="end" font-size="12" fill="{INK}">{fa(f"{100 * v:.1f}")}٪</text>'
    y += 3 * (BH + G) + 22
H = y + 40
svg = f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">' + svg + "</svg>"
d1 = R2["cross"]["diff_heading"]; d2 = R2["cross"]["diff_parent_child"]
f = lambda v: fa(f"{100 * v:+.1f}").replace("-", "−")
note = (f"<p class='note'>سهم پاسخ درست و کامل، واسنجی‌شده با بازبینی انسانی؛ ۸ پرسش بین‌سندی، ۲۴ حالت برای هر روش. "
        f"تفاوت نسخهٔ ۲ با یک‌مرحله‌ای: مبتنی بر عنوان {f(d1[0])} واحد درصد (از {f(d1[1])} تا {f(d1[2])})، والد و فرزند "
        f"{f(d2[0])} (از {f(d2[1])} تا {f(d2[2])}). در ۱۰۴ پرسش تک‌سندی تفاوتی دیده نشد. تحلیل اکتشافی است.</p>")
save("fig6_two_stage", "<h1>بازیابی دومرحله‌ای در پرسش‌های بین‌سندی</h1><p class='sub'>مرحلهٔ دوم سند لازمِ دیگر را از روی ارجاع صریح یا افراد نام‌برده در پرسش پیدا می‌کند؛ k ثابت است</p>"
     + legend(cols) + svg + note, H + 210)
