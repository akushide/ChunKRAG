"""Stage 1: structural audit of the converted markdown.

The regulations came from scans, so before any chunking we check what can be checked
mechanically: numbering continuity, the counts each regulation declares about itself
("این آیین‌نامه در «69» ماده و «46» تبصره ..."), table shape, and typical OCR artefacts.
Everything reported here should be fixed in the markdown source, not patched in code.
"""
import re
from collections import Counter, defaultdict

from .normalize import normalize, n_words, match_key

ITEM_RE = re.compile(r"^(\d+)\s*-\s*(\d+)\b")
NOTE_RE = re.compile(r"^تبصره\s*(\d+)?")
REPEAT_RE = re.compile(r"(?<!\S)(\S{3,}(?:\s+\S+){0,3})[\s،.]+\1(?!\S)")
DECL_RE = {
    "ماده": re.compile(r"«?(\d+)»?\s*ماده"),
    "تبصره": re.compile(r"«?(\d+)»?\s*تبصره"),
    "پیوست": re.compile(r"«?(\d+)»?\s*پیوست"),
}


def _is_note_heading(b):
    return b.kind == "text" and b.label.startswith("تبصره") and b.text.startswith(b.label + ":")


def _scopes(doc):
    """Numbering scopes: the main body (all فصل chapters together) and each appendix section."""
    scopes = defaultdict(list)
    for a in doc.articles:
        if a.chapter_kind == "فصل":
            scopes[("متن اصلی", "")].append(a)
        elif a.chapter_kind == "پیوست":
            scopes[(a.chapter, a.section if a.section_no else "")].append(a)
    return scopes


def _seq_problems(nums):
    probs = []
    c = Counter(nums)
    dup = sorted(n for n, k in c.items() if k > 1)
    if dup:
        probs.append(f"تکراری: {dup}")
    if nums:
        missing = [n for n in range(1, max(nums) + 1) if n not in c]
        if missing:
            probs.append(f"جاافتاده: {missing}")
        if nums != sorted(nums):
            probs.append("ترتیب شماره‌ها صعودی نیست")
    return probs


def audit(doc, source: str) -> dict:
    res = {"doc_id": doc.doc_id, "title": doc.title, "findings": [], "stats": {}}
    add = lambda sev, cat, msg, line=None: res["findings"].append(
        {"severity": sev, "category": cat, "msg": msg, "line": line})

    real = [a for a in doc.articles if a.number]
    tables_ = [(a, b) for a in doc.articles for b in a.blocks if b.kind == "table"]
    res["stats"] = {
        "chapters": len({a.chapter for a in doc.articles if a.chapter_kind == "فصل"}),
        "appendices": len({a.chapter for a in doc.articles if a.chapter_kind == "پیوست"}),
        "articles": len(real),
        "notes": sum(_is_note_heading(b) for a in doc.articles for b in a.blocks),
        "tables": len(tables_),
        "words": sum(n_words(b.text) for a in doc.articles for b in a.blocks),
    }

    for i in doc.issues:
        sev = "خطا" if i["kind"] in ("invalid_json", "unclosed_code", "duplicate_article", "empty_article") else "هشدار"
        add(sev, "ساختار", i["msg"], i["line"])

    # ---- numbering continuity + declared counts
    for (chapter, section), arts in _scopes(doc).items():
        where = chapter + (f" / {section}" if section else "")
        nums = [a.number for a in arts if a.number]
        for p in _seq_problems(nums):
            add("خطا", "شماره‌گذاری مواد", f"{where}: ماده‌های {p}")
        notes = sum(_is_note_heading(b) for a in arts for b in a.blocks)
        closing = [a for a in arts[-3:] if a.number and re.search(r"(مشتمل\s*بر|در)\s*«?\d+»?\s*(فصل|ماده|مقدمه)", a.blocks[0].text)]
        if closing:
            text = " ".join(b.text for b in closing[-1].blocks)
            for what, counted in (("ماده", len(nums)), ("تبصره", notes)):
                m = DECL_RE[what].search(text)
                if m and int(m.group(1)) != counted:
                    add("خطا", "شمارش اعلام‌شده", f"{where}: متن می‌گوید {m.group(1)} {what}، در فایل {counted} {what} شمرده شد",
                        closing[-1].line_no)
        elif nums:
            add("اطلاع", "شمارش اعلام‌شده", f"{where}: جملهٔ پایانی «مشتمل بر N ماده» پیدا نشد؛ شمارش قابل تطبیق نیست")

    # ---- inside each article: تبصره and item numbering
    for a in real:
        notes, items = [], []
        for b in a.blocks:
            if _is_note_heading(b):
                m = NOTE_RE.match(b.label)
                notes.append(int(m.group(1)) if m.group(1) else 0)
            elif b.kind == "text" and b.label and b.text.startswith(b.label + ":"):
                m = ITEM_RE.match(b.label)
                if m and not re.match(r"^\d+\s*-\s*\d+\s*-\s*\d+", b.label):     # 1-4-1 is a sub-item, not an item
                    items.append((int(m.group(1)), int(m.group(2))))
        numbered = [n for n in notes if n]
        if numbered and 0 in notes:
            add("هشدار", "تبصره", f"{a.label}: هم «تبصره» بدون شماره دارد هم شماره‌دار", a.line_no)
        # a new run of تبصره may restart at 1 after each بند; only gaps inside a run are suspicious
        run = []
        for n in numbered + [None]:
            if n is None or (run and n <= run[-1]):
                if run and run != list(range(1, len(run) + 1)) and run[0] != 1:
                    add("هشدار", "تبصره", f"{a.label}: شماره تبصره‌ها {run} از 1 شروع نمی‌شود", a.line_no)
                elif run and run != list(range(run[0], run[0] + len(run))):
                    add("هشدار", "تبصره", f"{a.label}: شماره تبصره‌ها پیوسته نیست {run}", a.line_no)
                run = []
            if n is not None:
                run.append(n)
        if items:
            probs = []
            first = sum(x == a.number and y != a.number for x, y in items)
            second = sum(y == a.number and x != a.number for x, y in items)
            alien = [f"{x}-{y}" for x, y in items if a.number not in (x, y)]
            if first and second:
                probs.append("شماره ماده گاهی سمت چپ و گاهی سمت راست خط تیره آمده (احتمال جابه‌جایی راست‌به‌چپ ارقام)")
            if alien:
                probs.append(f"بندهای ناسازگار با شماره ماده: {alien[:5]}")
            ks = [y if x == a.number else x for x, y in items if a.number in (x, y)]
            if ks and ks != list(range(1, len(ks) + 1)):
                probs.append(f"توالی بندها {ks}")
            if probs:
                add("هشدار", "شماره بندها", f"{a.label}: " + "؛ ".join(probs), a.line_no)

    # ---- tables
    empty_cells = []
    for a, b in tables_:
        t, tid = b.table, b.table_id or "بدون شناسه"
        line = getattr(b, "line_no", None)
        if t is None:
            continue
        if not getattr(b, "standard", True):
            add("هشدار", "جدول", f"{tid} ({a.label}): ساختار غیراستاندارد (headers/rows ندارد)؛ به صورت کلید: مقدار تخت شد", line)
            continue
        heads, rows = t.get("headers") or [], t.get("rows") or []
        bad = [i + 1 for i, r in enumerate(rows) if isinstance(r, list) and heads and len(r) != len(heads)]
        if bad:
            add("خطا", "جدول", f"{tid} ({a.label}): {len(heads)} ستون در سرستون ولی ردیف‌های {bad[:8]} تعداد خانهٔ متفاوت دارند", line)
        m = re.search(r"\d+", normalize(str(t.get("article") or "")))
        if m and a.number and int(m.group()) != a.number:
            add("هشدار", "جدول", f"{tid}: در JSON نوشته «{normalize(str(t['article']))}» ولی جدول زیر {a.name} قرار دارد", line)
        n_empty = sum(1 for r in rows if isinstance(r, list) for c in r if not str(c).strip())
        if n_empty:
            empty_cells.append(f"{tid}: {n_empty}")
    if empty_cells:
        add("اطلاع", "جدول", "خانه‌های خالی (ادغام سلول در اصل یا افتادگی در تبدیل؟) — " + "، ".join(empty_cells))

    # ---- OCR artefacts on the raw text
    raw_lines = source.replace("\r\n", "\n").split("\n")
    arabic = sum(l.count("ي") + l.count("ك") for l in raw_lines)
    if arabic:
        add("اطلاع", "نویسه", f"{arabic} نویسهٔ عربی «ي/ك» در متن هست (در نرمال‌سازی یکسان می‌شود)")
    in_code = False
    for no, l in enumerate(raw_lines, 1):
        if l.strip().startswith("```"):
            in_code = not in_code
        if in_code or l.lstrip().startswith(("|", "#")):
            continue
        nl = normalize(l)
        if re.match(r"^(تبصره|ماده)\s*\d*\s*[-–—:.]", nl):
            add("هشدار", "ساختار", f"خط با «{nl[:25]}…» شروع می‌شود ولی علامت عنوان (#) ندارد", no)
        for m in REPEAT_RE.finditer(nl):
            single_word_list = " " not in m.group(1) and "،" in m.group(0)     # "منظور از وزارت، وزارت علوم"
            if not re.fullmatch(r"[\d\s/.-]+", m.group(1)) and not single_word_list:
                add("هشدار", "تکرار", f"تکرار پشت‌سرهم «{m.group(1)}»", no)
    return res


SEV_ORDER = {"خطا": 0, "هشدار": 1, "اطلاع": 2}


def to_markdown(results) -> str:
    out = ["# گزارش ممیزی ساختاری آیین‌نامه‌ها", "",
           "این گزارش خودکار است و فقط چیزهایی را می‌گوید که از روی خود متن قابل وارسی است. "
           "هر مورد باید با تصویر اصلی مقایسه و در فایل md اصلاح شود.", ""]
    out += ["| سند | فصل | پیوست | ماده | تبصره | جدول | کلمه | خطا | هشدار |", "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        s, c = r["stats"], Counter(f["severity"] for f in r["findings"])
        out.append(f"| {r['title']} | {s['chapters']} | {s['appendices']} | {s['articles']} | {s['notes']} | "
                   f"{s['tables']} | {s['words']} | {c['خطا']} | {c['هشدار']} |")
    for r in results:
        out += ["", f"## {r['title']} ({r['doc_id']})", ""]
        by_cat = defaultdict(list)
        for f in sorted(r["findings"], key=lambda f: (SEV_ORDER[f["severity"]], f["line"] or 0)):
            by_cat[f["category"]].append(f)
        if not by_cat:
            out.append("موردی یافت نشد.")
        for cat, fs in by_cat.items():
            out += [f"### {cat}", ""]
            for f in fs:
                loc = f" (خط {f['line']})" if f["line"] else ""
                out.append(f"- **{f['severity']}**{loc}: {f['msg']}")
            out.append("")
    return "\n".join(out) + "\n"
