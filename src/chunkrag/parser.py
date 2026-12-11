"""Markdown -> Document(articles -> blocks).

The three regulations were converted from scans, so the markdown is not uniform:
articles appear as "## ماده 1 —", "## ماده 6.", "## مادۀ 1-", "### ماده 23."; appendix
titles are sometimes headings and sometimes plain lines; appendices contain level-1
section headings that are not chapters. The parser accepts all of these and records
every irregularity in Document.issues for the audit instead of silently guessing.
"""
import json
import re

from .model import Article, Block, Document
from .normalize import normalize
from . import tables

ORDINALS = {
    "اول": 1, "دوم": 2, "سوم": 3, "چهارم": 4, "پنجم": 5, "ششم": 6, "هفتم": 7, "هشتم": 8,
    "نهم": 9, "دهم": 10, "یازدهم": 11, "دوازدهم": 12, "سیزدهم": 13, "چهاردهم": 14, "پانزدهم": 15,
    "یک": 1, "دو": 2, "سه": 3, "چهار": 4, "پنج": 5, "شش": 6, "هفت": 7, "هشت": 8, "نه": 9,
    "ده": 10, "یازده": 11, "دوازده": 12, "سیزده": 13, "چهارده": 14, "پانزده": 15,
    "شانزده": 16, "هفده": 17, "هجده": 18, "نوزده": 19, "بیست": 20,
}
_ORD = "|".join(sorted(ORDINALS, key=len, reverse=True)) + r"|\d+"
CHAPTER_RE = re.compile(rf"^(فصل|پیوست)\s*(?:شماره\s*)?({_ORD})(?![ء-ی])\s*[:\-–—)ـ.،]*\s*(.*)$")
ARTICLE_RE = re.compile(r"^ماده\s*(\d+)[\s‌]*[-–—.:ـ]*\s*(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
COMMENT_RE = re.compile(r"^<!--\s*(.*?)\s*-->$")
TOC_LINK_RE = re.compile(r"^\s*[-*]\s*\[[^\]]+\]\(#[^)]*\)\s*$")
TITLE_LINE_RE = re.compile(r"^(دستورالعمل|موضوع|جدول)\s")
TOC_WORDS = ("فهرست مطالب", "فهرست")


def clean_title(t: str) -> str:
    t = t.replace("«", "").replace("»", "").replace("**", "")
    return re.sub(r"[\s\-–—ـ:؛.،]+$", "", t).strip()


def _is_toc_table(tbl) -> bool:
    if not isinstance(tbl, dict):
        return False
    heads = " ".join(str(h) for h in tbl.get("headers") or [])
    return "فهرست" in heads or "فهرست" in str(tbl.get("chapter", "")) or "صفحه" in heads


def parse_markdown(source: str, doc_id: str, title: str) -> Document:
    doc = Document(doc_id, title)
    lines = normalize(source.replace("\r\n", "\n")).split("\n")

    ch_kind, ch_no, ch_label, section, section_no = "", 0, "", "", 0
    cur = Article(doc_id, "", 0, "", 0, "مقدمه", line_no=1)
    label, pending_heading, text_buf = "", "", []
    await_title = 0          # >0 right after a chapter heading: next short lines may be its title
    skip_toc = False
    in_code, code_lang, code_buf, code_line, table_id = False, "", [], 0, ""
    md_table, md_table_line = [], 0

    def issue(kind, line_no, msg):
        doc.issues.append({"kind": kind, "line": line_no, "msg": msg})

    def flush_text():
        nonlocal pending_heading
        body = "\n".join(text_buf).strip()
        text_buf.clear()
        if not body and not pending_heading:
            return
        # the sub-heading stays on the same line as its first sentence, so no chunker can
        # leave a bare "تبصره 2:" at the end of a chunk
        head = f"{pending_heading}:" if pending_heading else ""
        blk = Block("text", label, " ".join(x for x in (head, body) if x))
        blk.heading_only = not body
        cur.blocks.append(blk)
        pending_heading = ""

    def add_table(tbl, tid, line_no, raw=""):
        flush_text()
        caption = ""
        for b in reversed(cur.blocks):
            if b.kind == "text" and not getattr(b, "heading_only", False):
                last = b.text.strip().split("\n")[-1].strip()
                if len(last) <= 250 and ("جدول" in last or last.endswith(":")):
                    caption = last.rstrip(":").strip()
                break
        blk = Block("table", label, "", tbl, tid, tables.table_title(tbl) or caption)
        blk.rows, blk.notes, blk.standard = tables.table_rows(tbl) if tbl is not None else (raw.split("\n"), [], False)
        blk.text = "\n".join([*blk.rows, *blk.notes])
        blk.line_no = line_no
        blk.heading_only = False
        cur.blocks.append(blk)

    def flush_md_table():
        if not md_table:
            return
        rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in md_table]
        rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c or "--") for c in r)]
        tbl = {"headers": rows[0], "rows": rows[1:]} if len(rows) > 1 else {"headers": [], "rows": rows}
        add_table(tbl, "", md_table_line)
        md_table.clear()

    def close_article():
        flush_text()
        flush_md_table()
        if any(not getattr(b, "heading_only", False) for b in cur.blocks):
            doc.articles.append(cur)
        elif cur.number:
            issue("empty_article", cur.line_no, f"«{cur.label}» عنوان دارد ولی متنی زیر آن نیست")

    def new_article(number, name, title_="", level=0, line_no=0):
        nonlocal cur, label, pending_heading
        close_article()
        cur = Article(doc_id, ch_kind, ch_no, ch_label, number, name, title_, section, section_no, level, line_no)
        label, pending_heading = "", ""

    for line_no, line in enumerate(lines, 1):
        stripped = line.strip()

        # ---- fenced blocks (tables as JSON)
        if stripped.startswith("```"):
            if not in_code:
                flush_text()
                flush_md_table()
                in_code, code_lang, code_buf, code_line = True, stripped[3:].strip().lower(), [], line_no
            else:
                in_code = False
                raw = "\n".join(code_buf)
                tbl = None
                if code_lang == "json":
                    try:
                        tbl = json.loads(raw)
                    except json.JSONDecodeError as e:
                        issue("invalid_json", code_line, f"جدول JSON نامعتبر: {e}")
                if skip_toc or _is_toc_table(tbl):
                    pass                                   # table of contents: not content
                else:
                    tid = (tbl.get("table_id") if isinstance(tbl, dict) else "") or table_id
                    add_table(tbl, tid or "", code_line, raw)
                    await_title = 0
                table_id = ""
            continue
        if in_code:
            code_buf.append(line)
            continue

        mc = COMMENT_RE.match(stripped)
        if mc:
            table_id = mc.group(1) if mc.group(1).startswith("table") else table_id
            continue
        if TOC_LINK_RE.match(stripped):
            continue

        if stripped.startswith("|"):
            if not skip_toc:
                if not md_table:
                    flush_text()
                    md_table_line = line_no
                md_table.append(stripped)
            continue
        flush_md_table()

        head = stripped[2:-2].strip() if len(stripped) > 4 and stripped.startswith("**") and stripped.endswith("**") else stripped
        m = HEADING_RE.match(head)
        if not m:
            if skip_toc:
                continue
            if await_title and stripped:
                if len(stripped) <= 250 and TITLE_LINE_RE.match(stripped):
                    if not stripped.startswith("موضوع") and ":" not in ch_label:
                        ch_label = f"{ch_label}: {clean_title(stripped)}"
                        cur.chapter = ch_label
                    await_title -= 1
                else:
                    await_title = 0
            text_buf.append(line)
            continue

        level, raw_title = len(m.group(1)), m.group(2).strip()
        title_ = clean_title(raw_title)
        skip_toc = False

        mch = CHAPTER_RE.match(title_) if level <= 2 else None
        mart = ARTICLE_RE.match(title_) if level <= 3 else None

        if title_.startswith(TOC_WORDS):
            close_article()
            cur = Article(doc_id, ch_kind, ch_no, ch_label, 0, "مقدمه", section=section, section_no=section_no, line_no=line_no)
            label, pending_heading, skip_toc = "", "", True
        elif mch:
            ch_kind = mch.group(1)
            ch_no = ORDINALS.get(mch.group(2)) or int(mch.group(2))
            word = mch.group(2)
            ch_label = f"{ch_kind} {'شماره ' if ch_kind == 'پیوست' else ''}{word}"
            if mch.group(3).strip():
                ch_label += f": {mch.group(3).strip()}"
            section, section_no = "", 0
            new_article(0, "مقدمه", level=level, line_no=line_no)
            await_title = 2
            if level != 1:
                issue("chapter_level", line_no, f"عنوان «{title_}» در سطح {level} آمده است (انتظار: سطح 1)")
        elif mart:
            await_title = 0
            if level != 2:
                issue("article_level", line_no, f"«{title_}» با {'#' * level} آمده است (انتظار: ##)")
            new_article(int(mart.group(1)), f"ماده {mart.group(1)}", mart.group(2).strip(), level, line_no)
        elif await_title and level <= 2 and not title_.startswith("مقدمه") and (":" not in ch_label or title_.startswith("موضوع")):
            # appendix title given as a heading right after "# پیوست شماره N"
            if ":" not in ch_label and not title_.startswith("موضوع"):
                appendix_title = re.split(r"\s+موضوع\s", title_)[0]
                ch_label = f"{ch_label}: {appendix_title}"
                cur.chapter = ch_label
            text_buf.append(raw_title)
            await_title -= 1
        elif title_.startswith("مقدمه"):
            await_title = 0
            if cur.number != 0 or cur.blocks or text_buf:
                # keep a title-only preamble together with its مقدمه
                if cur.number != 0:
                    new_article(0, "مقدمه", level=level, line_no=line_no)
                else:
                    flush_text()
            label, pending_heading = "مقدمه", ""
        elif level <= 2:
            # a heading at chapter/article level that is neither: a section inside the chapter
            await_title = 0
            if level == 1:
                issue("h1_not_chapter", line_no, f"عنوان سطح 1 «{title_}» فصل یا پیوست نیست؛ به عنوان بخش داخلی ثبت شد")
            section, section_no = title_, section_no + 1
            new_article(0, title_, level=level, line_no=line_no)
            pending_heading = title_
        else:
            await_title = 0
            flush_text()
            label, pending_heading = title_, title_

    if in_code:
        issue("unclosed_code", code_line, "بلوک ``` بسته نشده است")
    close_article()

    # Sections inside an appendix are of two kinds: separate sub-regulations that restart at
    # ماده 1 (kept in the uid), or mere groupings of one continuous numbering (dropped from it).
    by_chapter = {}
    for a in doc.articles:
        by_chapter.setdefault((a.chapter_kind, a.chapter_no), []).append(a)
    for arts in by_chapter.values():
        nums = [a.number for a in arts if a.number]
        if len(nums) == len(set(nums)):
            for a in arts:
                a.section_no = 0

    seen = {}
    for a in doc.articles:                    # duplicate numbers must not share a uid
        if a.number and a.uid in seen:
            issue("duplicate_article", a.line_no, f"{a.label} تکراری است (قبلی: خط {seen[a.uid]})")
        seen.setdefault(a.uid, a.line_no)
    return doc
