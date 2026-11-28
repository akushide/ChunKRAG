"""Make an anonymised copy of the repository for double-blind review (Online Resource 1).

Takes the files tracked by git, leaves out the submission package (the title page names the authors),
replaces author names and GitHub account links, checks that nothing identifying is left, and writes
    submission/online_resource_1.zip

    python tools/anonymize_repo.py
"""
import io
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "submission", "online_resource_1.zip")
TOP = "ChunKRAG-anonymised"

EXCLUDE = ("submission/", "tools/build_submission.py", "tools/anonymize_repo.py")
TEXT = (".md", ".py", ".json", ".jsonl", ".csv", ".txt", ".toml", ".cfg", ".yml", ".yaml", ".html", ".example",
        ".gitignore", ".tex", ".bib")

SUBS = [  # applied in order
    (re.compile(r"https?://github\.com/akushide/[\w.-]+"), "[repository link withheld for review]"),
    (re.compile(r"github\.com/akushide/[\w.-]+"), "[repository link withheld for review]"),
    (re.compile(r"akushide", re.I), "anonymous"),
    (re.compile(r"Akoushideh", re.I), "[Author]"),
    (re.compile(r"Seyedein", re.I), "[Author]"),
    (re.compile(r"Alireza", re.I), "[Author]"),
    (re.compile(r"علیرضا|آکوشیده|اکوشیده|عکوشیده|سیدین"), "[نویسنده]"),
]
CHECK = re.compile(r"akushide|akoushideh|seyedein|alireza|علیرضا|آکوشیده|اکوشیده|سیدین", re.I)

README = """# ChunKRAG: anonymised copy for review (Online Resource 1)

This archive accompanies the manuscript "Structure-Aware Chunking for Retrieval-Augmented Question Answering
over Persian University Regulations". Author names and repository links have been removed for double-blind
review; a public repository with a DOI will be cited on acceptance.

Where to find what the manuscript refers to:

| Manuscript | Path |
|---|---|
| Corpus: four documents in Markdown with embedded JSON tables (Sect. 3.1–3.2) | `data/` |
| Gold set, JSON/CSV, and expert-reviewed workbooks (Sect. 3.3–3.4, Table 5) | `gold/` |
| Analysis plan with dated amendments (Sect. 4.6) | `docs/analysis_plan.md` |
| Frozen retrieval contexts, answers, judge outputs, human labels | `out/` |
| Main and two-stage analyses (Sect. 5–6) | `reports/final_analysis.*`, `reports/two_stage_analysis*.*` |
| Token cost and timing benchmark (Sect. 5.7, Tables 10–12, A1) | `reports/token_cost.json`, `reports/timing_bench.md` |
| Assistant: live samples and logged session (Sect. 7, Tables 13–14) | `reports/assistant_samples.md`, `out/assistant/log.jsonl` |
| Code: chunkers, retrieval, two-stage, generation, judges, calibration, assistant | `src/chunkrag/`, `tools/` |
| Tests | `tests/` |

Setup and commands are in `README.md`. Running generation or judging needs a Groq API key (see
`Keys.env.example`); every reported number can be recomputed from the files in `out/` without one.
"""


OFFICE = (".xlsx", ".docx", ".pptx")
META = re.compile(r"(<(dc:creator|cp:lastModifiedBy|Company|Manager)>)[^<]*(</\2>)")


def scrub_office(data):
    """Blank author fields in an Office file's metadata; also check its XML parts for names."""
    src = zipfile.ZipFile(io.BytesIO(data))
    buf, found = io.BytesIO(), False
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            part = src.read(info.filename)
            if info.filename.endswith((".xml", ".rels")):
                text = part.decode("utf-8")
                if info.filename.startswith("docProps/"):
                    text = META.sub(r"\1\3", text)
                found |= bool(CHECK.search(text))
                part = text.encode("utf-8")
            dst.writestr(info, part)
    return buf.getvalue(), found


def tracked():
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [f for f in files.decode().split("\0") if f and not f.startswith(EXCLUDE)]


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    changed, leftovers = [], []
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(f"{TOP}/README_REVIEWERS.md", README)
        for f in tracked():
            data = open(os.path.join(ROOT, f), "rb").read()
            if f.endswith(TEXT) or os.path.basename(f) in TEXT:
                text = data.decode("utf-8")
                new = text
                for pat, rep in SUBS:
                    new = pat.sub(rep, new)
                if new != text:
                    changed.append(f)
                if CHECK.search(new):
                    leftovers.append(f)
                data = new.encode("utf-8")
            elif f.endswith(OFFICE):
                data, found = scrub_office(data)
                changed.append(f + " (metadata)")
                if found:
                    leftovers.append(f)
            elif CHECK.search(data.decode("latin-1")):
                leftovers.append(f)
            z.writestr(f"{TOP}/{f}", data)
    n = len(zipfile.ZipFile(OUT).namelist())
    print(f"{OUT}: {n} files, {os.path.getsize(OUT) / 1e6:.1f} MB")
    print("anonymised:", ", ".join(changed) or "none")
    if leftovers:
        sys.exit("identifying strings left in: " + ", ".join(leftovers))


if __name__ == "__main__":
    main()
