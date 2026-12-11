#!/usr/bin/env python3
"""Create a machine-readable, secret-safe reproducibility manifest for ChunKRAG.

Run from the repository root:
    python tools/make_repro_manifest.py --out reports/reproducibility_manifest.json

The manifest records the current Git state, interpreter and selected package versions, declared
models/M19 provenance, SHA-256/size inventories of source data and research artifacts, and the
metadata plus hashes of local embedding assets. It intentionally excludes credentials, user chat
logs, generated manuscript files, virtual environments, Git internals, and the manifest itself.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone


MANIFEST_SCHEMA = "chunkrag-reproducibility-manifest/v1"
PACKAGE_NAMES = (
    "numpy", "sentence-transformers", "torch", "openai", "pandas", "python-dotenv",
    "transformers", "tiktoken",
)
ROOTS = (
    ".gitignore", "README.md", "pyproject.toml", "requirements-rag.txt",
    "src", "tests", "tools", "docs", "data", "gold", "reports",
    "out/articles.jsonl", "out/audit.md", "out/chunk_stats.md", "out/chunks", "out/emb",
    "out/retrieval", "out/answers", "out/judge", "out/timing",
)
EXCLUDED_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", "out/assistant"}
EXCLUDED_NAMES = {"Keys.env", "reproducibility_manifest.json"}
EXCLUDED_SUFFIXES = {".pyc", ".pdf", ".docx", ".xlsx", ".zip", ".rar", ".swp"}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_rel(path, root):
    return path.relative_to(root).as_posix()


def is_excluded(path, root, output_rel):
    rel = safe_rel(path, root)
    parts = rel.split("/")
    if rel == output_rel or rel.startswith("out/assistant/") or path.name in EXCLUDED_NAMES or path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    if any(part in EXCLUDED_DIRS for part in parts[:-1]):
        return True
    if path.name.endswith(".env") and path.name != "Keys.env.example":
        return True
    return False


def inventory(root, output_rel):
    files, excluded = [], []
    seen = set()
    for item in ROOTS:
        path = root / item
        if not path.exists():
            continue
        candidates = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
        for file in candidates:
            rel = safe_rel(file, root)
            if rel in seen:
                continue
            seen.add(rel)
            if is_excluded(file, root, output_rel):
                excluded.append(rel)
                continue
            files.append({"path": rel, "size_bytes": file.stat().st_size, "sha256": sha256_file(file)})
    return sorted(files, key=lambda row: row["path"]), sorted(excluded)


def run_git(root, *args):
    try:
        result = subprocess.run(["git", "-C", str(root), *args], text=True, capture_output=True,
                                timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "error": str(exc)}
    return {"available": result.returncode == 0, "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(), "returncode": result.returncode}


def git_info(root):
    head = run_git(root, "rev-parse", "HEAD")
    describe = run_git(root, "describe", "--tags", "--always", "--dirty")
    status = run_git(root, "status", "--porcelain=v1")
    semantic = run_git(root, "diff", "--ignore-space-at-eol", "--name-only")
    data_tag = run_git(root, "rev-list", "-n", "1", "data-v1.0")
    return {
        "head": head.get("stdout", ""),
        "describe": describe.get("stdout", ""),
        "status_porcelain": status.get("stdout", "").splitlines(),
        "semantic_modified_paths_ignore_eol": semantic.get("stdout", "").splitlines(),
        "data_v1_0_commit": data_tag.get("stdout", ""),
        "git_available": bool(head.get("available")),
        "git_errors": [x for x in (head.get("stderr", ""), describe.get("stderr", ""),
                                     status.get("stderr", ""), semantic.get("stderr", ""),
                                     data_tag.get("stderr", "")) if x],
    }


def package_versions():
    versions = {}
    for package in PACKAGE_NAMES:
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    return versions


def embedding_info(root):
    emb = root / "out" / "emb"
    info = {"directory": "out/emb", "git_ignored_by_default": True, "sets": [], "missing": not emb.is_dir()}
    if not emb.is_dir():
        return info
    for meta in sorted(emb.glob("*.meta.json")):
        record = {"metadata_file": meta.name, "metadata_sha256": sha256_file(meta)}
        try:
            record["metadata"] = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            record["metadata_error"] = str(exc)
        stem = meta.name[:-len(".meta.json")]
        assets = []
        for suffix in (".npy", ".ids.json"):
            asset = emb / f"{stem}{suffix}"
            assets.append({"file": asset.name, "exists": asset.is_file(),
                           "size_bytes": asset.stat().st_size if asset.is_file() else None,
                           "sha256": sha256_file(asset) if asset.is_file() else None})
        record["assets"] = assets
        info["sets"].append(record)
    return info


def model_declarations():
    return {
        "embedding_model": "multilingual-e5-large",
        "embedding_prefixes": {"chunks": "passage: ", "questions": "query: "},
        "generator_default": "openai/gpt-oss-120b",
        "second_llm_judge": "qwen/qwen3.8-27b",
        "matched_context_tokenizer_default": "o200k_base",
        "m19": {
            "repository": "https://github.com/akushide/M19-RAG-Judge-Benchmark",
            "expected_commit": "80909319144f4dc871c6c35f9c5359bc8392c8a7",
            "use": "read-only local clone; helper source SHA-256 is recorded in answer rows",
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="reports/reproducibility_manifest.json",
                        help="manifest path, relative to repository root")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()
    output = (root / args.out).resolve()
    try:
        output_rel = safe_rel(output, root)
    except ValueError:
        raise SystemExit("--out must be inside the repository root")
    output.parent.mkdir(parents=True, exist_ok=True)
    files, excluded = inventory(root, output_rel)
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "repository": {"name": "ChunKRAG", "root": ".", "git": git_info(root)},
        "runtime": {
            "python": sys.version.replace("\n", " "),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "packages": package_versions(),
        },
        "declared_models_and_external_code": model_declarations(),
        "embedding_assets": embedding_info(root),
        "inventory": {"algorithm": "SHA-256 over raw file bytes", "files": files,
                      "file_count": len(files), "total_bytes": sum(row["size_bytes"] for row in files)},
        "exclusions": {
            "excluded_paths_encountered": excluded,
            "rules": [
                "Keys.env and other .env files are excluded; Keys.env.example is retained.",
                "out/assistant is excluded because it can contain interactive user data.",
                "PDF, Office, ZIP/RAR, virtual-environment, Git-internal, bytecode, swap files, and this manifest are excluded.",
            ],
        },
        "caveats": [
            "This manifest supports artifact replay and integrity checking. Rebuilding embeddings and rerunning API-backed generation/judging require the recorded software, local models, M19 revision, and provider availability.",
            "Raw-byte SHA-256 changes when line endings change. Use `git diff --ignore-space-at-eol` to distinguish semantic edits from LF/CRLF conversion noise.",
            "The historical `data-v1.0` tag alone is not a complete final-analysis release; it predates later analysis code and artifacts. Record a clean immutable release commit/tag before submission.",
            "Legacy matched-context output without `context_text` and `context_sha256` cannot establish the exact truncated evidence shown to a model. Use a new provenance-aware rerun for that analysis.",
        ],
    }
    with output.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"wrote {output_rel}: {len(files)} files, {manifest['inventory']['total_bytes']} bytes")


if __name__ == "__main__":
    main()
