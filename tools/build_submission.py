"""Build the Springer *Artificial Intelligence and Law* submission package.

Input: the paper exported from the working draft as Markdown.
Output (in submission/):
    manuscript_anonymised.docx   blinded manuscript (no names, no declarations)
    title_page.docx              title, authors, declarations (separate file for double-blind review)
    figures/FigN.tif / FigN.eps  174 mm wide; TIFF 600 dpi, EPS vector where the source is vector
    checklist.md                 what still has to be filled in before upload

    python tools/build_submission.py path/to/paper.md
"""
import os
import re
import shutil
import subprocess
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIGSRC = os.path.join(ROOT, "reports", "figures", "submission")
PAPER = os.path.join(ROOT, "reports", "figures", "paper")
OUT = os.path.join(ROOT, "submission")
FIGOUT = os.path.join(OUT, "figures")
WIDTH_MM = 174
DPI = 600

# Fig. number in the paper -> source file (vector PDF where available)
FIGS = {1: "fig1_pipeline", 2: "fig2_chunking", 3: "fig3_main_result", 4: "fig4_contrasts",
        5: "fig5_k_bylaw", 6: "fig8_token_cost", 7: "fig6_two_stage", 8: "fig7_assistant"}

TITLE = ("Structure-Aware Chunking for Retrieval-Augmented Question Answering over Persian University "
         "Regulations: A Human-Calibrated Evaluation and a Deployed Assistant")

# local paths in the draft -> wording for the journal (Online Resource = supplementary material)
PATHS = {
    " (reports/timing\\_bench.md)": " (Online Resource 1)",
    "(reports/timing\\_bench.md)": "(Online Resource 1)",
    "full Persian answers, sources and logs in reports/assistant\\_samples.md": "full Persian answers, sources and logs in Online Resource 1",
    "logged in out/assistant/log.jsonl": "log in Online Resource 1",
    "(src/chunkrag/assistant.py)": "(code in the released repository)",
}


def figures():
    os.makedirs(FIGOUT, exist_ok=True)
    width_px = round(WIDTH_MM / 25.4 * DPI)
    for n, stem in FIGS.items():
        pdf = os.path.join(FIGSRC, stem + ".pdf")
        if os.path.exists(pdf):
            subprocess.run(["pdftops", "-eps", pdf, os.path.join(FIGOUT, f"Fig{n}.eps")], check=True)
            tmp = os.path.join(FIGOUT, f"_fig{n}")
            subprocess.run(["pdftoppm", "-png", "-r", "1200", "-singlefile", pdf, tmp], check=True)
            png = tmp + ".png"
        else:  # screenshot figure: raster only
            png = os.path.join(PAPER, stem + ".png")
        im = Image.open(png).convert("RGB")
        im = im.resize((width_px, round(im.height * width_px / im.width)), Image.LANCZOS)
        im.save(os.path.join(FIGOUT, f"Fig{n}.tif"), dpi=(DPI, DPI), compression="tiff_lzw")
        im.resize((im.width // 3, im.height // 3), Image.LANCZOS).save(os.path.join(FIGOUT, f"_prev{n}.png"))
        if png.startswith(os.path.join(FIGOUT, "_fig")):
            os.remove(png)


def split_sections(md):
    """Return (body before Declarations, declarations block, references+after)."""
    d = md.index("\n## Declarations\n")
    r = md.index("\n## References\n")
    return md[:d], md[d:r], md[r:]


def manuscript_md(md):
    body, decl, refs = split_sections(md)
    lines = body.split("\n")
    # drop draft title, byline and working-title line
    start = next(i for i, ln in enumerate(lines) if ln.startswith("## Abstract"))
    body = "\n".join(lines[start:])
    figno = iter(range(1, 9))

    def img(m):
        n = next(figno)
        return f"![]({os.path.join(FIGOUT, f'_prev{n}.png')}){{width=6.85in}}"

    body = re.sub(r"&#91;image: [^\]]*\\\]", img, body)
    body = re.sub(r"```latex\n(.*?)\n```", lambda m: "$$" + m.group(1).strip() + "$$", body, flags=re.S)
    body = re.sub(r"^(Fig\. \d+) ", r"**\1** ", body, flags=re.M)              # bold every figure label
    body = re.sub(r"^(\*\*Table [0-9A]+\*\* .*?)\.[ \t]*$", r"\1", body, flags=re.M)  # no trailing full stop
    body = re.sub(r"\[([^\]]*link withheld[^\]]*)\]\([^)]*\)", r"\1", body)       # drop the repository URL
    for a, b in PATHS.items():
        body = body.replace(a, b)
    refs = re.sub(r"\n\*Before submission:.*?\*\s*$", "\n", refs, flags=re.S)
    meta = f"---\ntitle: \"{TITLE}\"\n---\n\n"
    leftovers = [p for p in ("reports/", "out/", "src/", "github.com", "akushide", "Alireza") if p in body + refs]
    return meta + body.rstrip() + "\n" + refs, leftovers, decl


def reference_docx(path):
    subprocess.run(["pandoc", "-o", path, "--print-default-data-file", "reference.docx"], check=True)


def fix_styles(doc):
    wanted = {"Normal", "Body Text", "First Paragraph", "Compact", "Title", "Heading 1", "Heading 2",
              "Heading 3", "Abstract", "Bibliography", "Image Caption", "Table Caption"}
    # match on the stored name: pandoc writes "Heading 2", which python-docx's lookup by name misses
    for s in doc.styles:
        name = s.name
        if name not in wanted:
            continue
        s.font.name = "Times New Roman"
        rpr = s.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
        for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(k), "Times New Roman")
        for k in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rf.get(qn(k)) is not None:
                del rf.attrib[qn(k)]
        if rf.getparent() is None:
            rpr.append(rf)
        s.font.color.rgb = RGBColor(0, 0, 0)
        s.font.size = Pt({"Title": 16, "Heading 1": 13, "Heading 2": 12, "Heading 3": 12}.get(name, 12))
        if name.startswith("Heading") or name == "Title":
            s.font.bold = True
            s.font.italic = name == "Heading 3"
        pf = s.paragraph_format
        pf.line_spacing = 1.5
        pf.space_after = Pt(6)
        col = rpr.find(qn("w:color"))
        if col is not None and col.get(qn("w:themeColor")) is not None:
            del col.attrib[qn("w:themeColor")]


def finish(path, line_numbers):
    doc = Document(path)
    fix_styles(doc)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = int(210 / 25.4 * 914400), int(297 / 25.4 * 914400)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, int(25 / 25.4 * 914400))
    if line_numbers:
        ln = OxmlElement("w:lnNumType")
        ln.set(qn("w:countBy"), "1")
        ln.set(qn("w:restart"), "continuous")
        sec._sectPr.append(ln)
    # page number in footer
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        r = p.add_run()
        if kind:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), kind)
            r._r.append(fc)
        else:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = text
            r._r.append(it)
    # tables: 10 pt, single spacing, so wide tables fit the page
    for t in doc.tables:
        t.style = doc.styles["Table"] if "Table" in [s.name for s in doc.styles] else t.style
        for row in t.rows:
            for c in row.cells:
                for para in c.paragraphs:
                    para.paragraph_format.line_spacing = 1.0
                    para.paragraph_format.space_after = Pt(0)
                    for r in para.runs:
                        r.font.size = Pt(10)
    doc.save(path)


def title_page_md(decl):
    decl = decl.replace("\n## Declarations\n", "\n## Declarations\n", 1)
    decl = re.sub(r"\n\*For double-blind review.*?\*\n", "\n", decl, flags=re.S)
    decl = decl.replace("withheld for double-blind review", "https://github.com/akushide/ChunKRAG")
    return f"""---
title: "{TITLE}"
---

**Authors**

Alireza Akoushideh^1,\\*^ \\[and co-authors, in order\\]

^1^ \\[Department / unit\\], National University of Skills (Technical and Vocational University), \\[city\\], Iran

^\\*^ Corresponding author: \\[e-mail\\]; ORCID: \\[0000-0000-0000-0000\\]

**Acknowledgements** \\[Thank the domain expert who reviewed the gold set and labelled the validation sample, if not an author, and the colleague who reviewed the converted bylaws.\\]
{decl}
"""


def main(src):
    md = open(src, encoding="utf-8").read()
    os.makedirs(OUT, exist_ok=True)
    figures()
    ms, leftovers, decl = manuscript_md(md)
    ref = os.path.join(OUT, "_reference.docx")
    reference_docx(ref)
    for name, text, lines in (("manuscript_anonymised", ms, True), ("title_page", title_page_md(decl), False)):
        mdp = os.path.join(OUT, f"_{name}.md")
        open(mdp, "w", encoding="utf-8").write(text)
        out = os.path.join(OUT, f"{name}.docx")
        subprocess.run(["pandoc", mdp, "-f", "markdown+tex_math_dollars", "-o", out, "--reference-doc", ref],
                       check=True)
        finish(out, lines)
    for d in (OUT, FIGOUT):
        for f in os.listdir(d):
            if f.startswith("_"):
                os.remove(os.path.join(d, f))
    print("leftover identifying strings:", leftovers or "none")


if __name__ == "__main__":
    main(sys.argv[1])
