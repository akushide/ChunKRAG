"""Render tables as self-describing text rows, so that a chunk holding only some rows
of a table is still understandable ("ستون: مقدار | ستون: مقدار")."""
import json

SKIP_KEYS = {"table_id", "type", "chapter", "article", "headers", "rows", "columns"}
TITLE_KEYS = ("title", "caption", "table_title", "name")


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return "؛ ".join(x for x in (_cell(i) for i in v) if x)
    if isinstance(v, dict):
        return "؛ ".join(f"{k}: {c}" for k, v2 in v.items() if (c := _cell(v2)))
    s = " ".join(str(v).split())          # a cell never contains a line break: one row = one line
    return "" if set(s) <= set("-–—_. ") else s


def _flatten(obj, prefix=""):
    """Fallback for non-standard table JSON: one 'path: value' line per leaf."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("table_id", "type"):
                continue
            yield from _flatten(v, f"{prefix}{k} / " if isinstance(v, (dict, list)) else f"{prefix}{k}")
    elif isinstance(obj, list):
        if all(not isinstance(x, (dict, list)) for x in obj):
            if (c := _cell(obj)):
                yield f"{prefix.rstrip(' /')}: {c}"
        else:
            for x in obj:
                yield from _flatten(x, prefix)
    elif (c := _cell(obj)):
        yield f"{prefix.rstrip(' /')}: {c}"


def table_title(table) -> str:
    if isinstance(table, dict):
        for k in TITLE_KEYS:
            if isinstance(table.get(k), str) and table[k].strip():
                return table[k].strip()
    return ""


def table_rows(table):
    """-> (rows: list[str], notes: list[str], standard: bool)"""
    if not isinstance(table, dict):
        return list(_flatten(table)), [], False
    headers = table.get("headers") or table.get("columns")
    rows = table.get("rows")
    notes = [f"{_cell(v)}" for k, v in table.items()
             if k not in SKIP_KEYS and k not in TITLE_KEYS and _cell(v)]
    if not isinstance(rows, list) or not rows:
        return list(_flatten(table)), [], False
    headers = [_cell(h) for h in headers] if isinstance(headers, list) else []
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append(" | ".join(f"{k}: {c}" for k, v in r.items() if (c := _cell(v))))
        elif isinstance(r, list):
            cells = []
            for i, v in enumerate(r):
                c = _cell(v)
                if not c:
                    continue
                h = headers[i] if i < len(headers) and headers[i] else ""
                cells.append(f"{h}: {c}" if h else c)
            out.append(" | ".join(cells))
        else:
            out.append(_cell(r))
    return [x for x in out if x], notes, True


def dumps(table) -> str:
    return json.dumps(table, ensure_ascii=False, separators=(",", ":"))
