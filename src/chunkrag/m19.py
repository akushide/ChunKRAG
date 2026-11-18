"""Read-only bridge to the M19 RAG-Judge benchmark code.

The study reuses the generation and judging code of
    https://github.com/akushide/M19-RAG-Judge-Benchmark   (pinned commit: M19_COMMIT)
without copying or modifying it. Point M19_DIR (env or --m19 argument) at a local clone.

* Platform helpers (context assembly, continuation merging, completeness check, citation
  stripping) are taken from 05_interactive_platform/Interactive_RAG_24_multi_witness_audit.py,
  i.e. script version 24 used in the M19 paper. That file is a Streamlit app that needs an API
  key at import time, so the needed top-level definitions are extracted with `ast` and executed
  in an isolated namespace; their source is hashed and logged.
* Judges: 04_judges/M19_Advanced_Judges.py (LLM reference/evidence judge, NLI judge) and
  04_judges/QA_ChromaDB_LocalJudging_v3_numeric_fix.py (reference agreement, numeric flag)
  are imported as modules. Only the domain sentence of the LLM-judge system prompt is
  replaced at run time (Mabhas 19 -> university bylaws); the file on disk is never changed.
"""
import ast
import hashlib
import importlib.util
import os
import re
import subprocess

M19_COMMIT = "80909319144f4dc871c6c35f9c5359bc8392c8a7"
PLATFORM = "05_interactive_platform/Interactive_RAG_24_multi_witness_audit.py"
ADV_JUDGES = "04_judges/M19_Advanced_Judges.py"
REF_JUDGE = "04_judges/QA_ChromaDB_LocalJudging_v3_numeric_fix.py"

PLATFORM_NAMES = ["MAX_CONTEXT", "DEPTH_K", "DEPTH_MAX_TOKENS",
                  "_CIT_NUM", "_CIT_LABEL", "_CIT_ITEM", "_CIT_GROUP", "_CIT_INLINE",
                  "compose_context", "_merge_continuation", "_looks_unfinished",
                  "strip_synthetic_citations", "clean_display_citations"]

DOMAIN_M19_JUDGE = "Iran National Building Regulations (Mabhas 19)"
DOMAIN_TVU_JUDGE = "the employment and financial bylaws of the National University of Skills (Iran)"


def m19_dir(path=None):
    d = path or os.environ.get("M19_DIR")
    if not d or not os.path.isdir(d):
        raise SystemExit("Set M19_DIR (or --m19) to a local clone of M19-RAG-Judge-Benchmark")
    return os.path.abspath(d)


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def provenance(path=None):
    """Commit of the clone (if git is available) and sha256 of each reused file."""
    d = m19_dir(path)
    try:
        head = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True,
                              text=True, timeout=10).stdout.strip()
    except Exception:
        head = ""
    files = {}
    for rel in (PLATFORM, ADV_JUDGES, REF_JUDGE):
        with open(os.path.join(d, rel), encoding="utf-8") as f:
            files[rel] = sha256_text(f.read())
    return {"m19_dir": d, "m19_head": head, "m19_expected": M19_COMMIT,
            "m19_commit_ok": head in ("", M19_COMMIT) or None, "files_sha256": files}


def extract(source, names):
    """Return {name: object} for top-level assignments/functions in `source` (no other code runs)."""
    tree = ast.parse(source)
    keep = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            keep.append(node)
        elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            keep.append(node)
    found = {n.name if isinstance(n, ast.FunctionDef) else n.targets[0].id for n in keep}
    missing = set(names) - found
    if missing:
        raise SystemExit(f"M19 source no longer defines: {sorted(missing)}")
    mod = ast.Module(body=keep, type_ignores=[])
    ns = {"re": re, "os": os}
    exec(compile(mod, "<m19-extract>", "exec"), ns)
    return {k: ns[k] for k in names}, sha256_text(ast.unparse(mod))


def platform_helpers(path=None):
    d = m19_dir(path)
    with open(os.path.join(d, PLATFORM), encoding="utf-8") as f:
        return extract(f.read(), PLATFORM_NAMES)


def load_module(path, rel, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(m19_dir(path), rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def advanced_judges(path=None, model=None):
    """M19_Advanced_Judges with the judge's domain sentence adapted (in memory only)."""
    if model:
        os.environ["M19_LLM_MODEL"] = model
    mod = load_module(path, ADV_JUDGES, "m19_advanced_judges")
    if DOMAIN_M19_JUDGE not in mod.LLM_SYSTEM:
        raise SystemExit("M19 LLM judge prompt changed; update DOMAIN_M19_JUDGE")
    mod.LLM_SYSTEM = mod.LLM_SYSTEM.replace(DOMAIN_M19_JUDGE, DOMAIN_TVU_JUDGE)
    mod.PROMPT_VERSION = mod.PROMPT_VERSION + "+tvu-domain"
    return mod


def reference_judge(path=None):
    return load_module(path, REF_JUDGE, "m19_reference_judge_v3")
