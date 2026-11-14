"""Three chunking strategies with one common output record.

A. fixed   : sliding window of N words with O words overlap over the flattened document.
             Knows nothing about structure (the baseline of the study).
B. heading : one chunk per article (ماده); an article longer than max_words is split at
             sub-heading boundaries (تبصره / بند), never in the middle of a sentence or table row.
C. parent_child : small children are embedded and searched; the parent (whole article, or a
             large part of a very long one) is what the LLM reads.

Every chunk lists the articles it covers (`refs`, by Article.uid). That is what lets one
gold set (question -> article uid) score all strategies with the same metric.
"""
import hashlib
import re
from collections import Counter
from dataclasses import dataclass

from .normalize import n_words

SENT_RE = re.compile(r"(?<=[.!؟؛])\s+")


def _id(*parts) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:12]


def header(doc, art, extra="") -> str:
    name = f"{art.name}: {art.title}" if art.title else art.name
    return "[" + " | ".join(x for x in (doc.title, art.chapter, art.section if art.section != art.name else "", name, extra) if x) + "]"


# ------------------------------------------------------------------ atoms
@dataclass
class Atom:
    """Smallest unit that is never cut: a sentence or a table row."""
    text: str
    words: int
    block: int            # index of the block inside the article
    newline: bool         # starts on a new line (else joined with a space)
    kind: str             # "text" | "table"
    ctx: str = ""         # for table rows: what to repeat when a chunk starts mid-table
    first: bool = False   # first atom of its block
    label: str = ""


def _hard_split(text, limit):
    w = text.split()
    return [" ".join(w[i:i + limit]) for i in range(0, len(w), limit)]


def atoms_of(article, limit):
    out = []
    for bi, b in enumerate(article.blocks):
        start = len(out)
        if b.kind == "table":
            ctx = f"(ادامه جدول: {b.caption})" if b.caption and n_words(b.caption) <= 20 else "(ادامه جدول)"
            for line in b.text.split("\n"):
                for piece in ([line] if n_words(line) <= limit else _hard_split(line, limit)):
                    if piece.strip():
                        out.append(Atom(piece, n_words(piece), bi, True, "table", ctx, label=b.label))
        else:
            for line in b.text.split("\n"):
                if not line.strip():
                    continue
                nl = True
                for sent in SENT_RE.split(line.strip()):
                    for piece in ([sent] if n_words(sent) <= limit else _hard_split(sent, limit)):
                        if piece.strip():
                            out.append(Atom(piece.strip(), n_words(piece), bi, nl, "text", label=b.label))
                            nl = False
        if len(out) > start:
            out[start].first = True
    return out


def join(atoms) -> str:
    s = ""
    for i, a in enumerate(atoms):
        if i == 0:
            s = (a.ctx + "\n" if a.kind == "table" and a.ctx and not a.first else "") + a.text
        else:
            s += ("\n" if a.newline else " ") + a.text
    return s


def _size(atoms):
    return sum(a.words for a in atoms)


def pack(atoms, max_words, overlap=0, by_block=False):
    """Greedy packing of atoms into groups of at most max_words.
    by_block=True closes a group at a block boundary whenever the next whole block does not fit
    (structure-preserving split); overlap>0 repeats trailing text atoms at the start of the next group."""
    if not atoms:
        return []
    if by_block:
        blocks = []
        for a in atoms:
            if blocks and blocks[-1][0].block == a.block:
                blocks[-1].append(a)
            else:
                blocks.append([a])
        units = []
        for blk in blocks:
            units.extend([blk] if _size(blk) <= max_words else pack(blk, max_words))
    else:
        units = [[a] for a in atoms]

    groups, cur = [], []
    for u in units:
        if cur and _size(cur) + _size(u) > max_words:
            groups.append(cur)
            carry = []
            if overlap:
                for a in reversed(cur):
                    if a.kind != "text" or _size(carry) + a.words > overlap:
                        break
                    carry.insert(0, a)
                while carry and _size(carry) + _size(u) > max_words:
                    carry.pop(0)
            cur = list(carry)
        cur = cur + u
    if cur:
        groups.append(cur)

    # a very small tail is merged back when it still fits reasonably
    if len(groups) > 1 and not overlap:
        tail = groups[-1]
        if _size(tail) < max_words * 0.2 and _size(groups[-2]) + _size(tail) <= max_words * 1.2:
            groups[-2] = groups[-2] + tail
            groups.pop()
    return groups


def _record(doc, strategy, config, idx, text, refs, **extra):
    primary = refs[0]["uid"] if refs else ""
    return {
        "id": _id(doc.doc_id, strategy, config, idx, text),
        "doc_id": doc.doc_id, "strategy": strategy, "config": config, "index": idx,
        "text": text, "n_words": n_words(text),
        "refs": refs, "primary": primary,
        **extra,
    }


def _ref(art, words):
    return {"uid": art.uid, "label": art.label, "words": words}


def _meta(art, group):
    labels = list(dict.fromkeys(a.label for a in group if a.label))
    return {"chapter": art.chapter, "article": art.name, "article_no": art.number,
            "labels": labels, "has_table": any(a.kind == "table" for a in group)}


# ------------------------------------------------------------------ A. fixed window
def flat_words(doc):
    """The document as one stream of (word, article) pairs, headings included."""
    stream, chapter = [], None
    for art in doc.articles:
        parts = []
        if art.chapter != chapter:
            chapter = art.chapter
            if chapter:
                parts.append(chapter)
        if art.number:
            parts.append(f"{art.name}: {art.title}" if art.title else art.name)
        parts.extend(b.text for b in art.blocks)
        for w in "\n".join(parts).split():
            stream.append((w, art))
    return stream


def chunk_fixed(doc, size=200, overlap=40):
    assert 0 <= overlap < size
    stream = flat_words(doc)
    config = f"w{size}_o{overlap}"
    out, step, i = [], size - overlap, 0
    while i < len(stream):
        win = stream[i:i + size]
        counts, arts = Counter(), {}
        for _, a in win:
            counts[a.uid] += 1
            arts[a.uid] = a
        refs = [_ref(arts[u], c) for u, c in counts.most_common()]
        out.append(_record(doc, "fixed", config, len(out), " ".join(w for w, _ in win), refs,
                           parent_id=None, start_word=i))
        if i + size >= len(stream):
            break
        i += step
    return out


# ------------------------------------------------------------------ B. heading based
def chunk_heading(doc, max_words=350):
    config = f"max{max_words}"
    out = []
    for art in doc.articles:
        groups = pack(atoms_of(art, max_words), max_words, by_block=True)
        for part, g in enumerate(groups, 1):
            tag = f"بخش {part} از {len(groups)}" if len(groups) > 1 else ""
            text = header(doc, art, tag) + "\n" + join(g)
            out.append(_record(doc, "heading", config, len(out), text, [_ref(art, _size(g))],
                               parent_id=None, part=part, parts=len(groups), **_meta(art, g)))
    return out


# ------------------------------------------------------------------ C. parent / child
def chunk_parent_child(doc, parent_max=600, child_words=90, child_overlap=20):
    config = f"p{parent_max}_c{child_words}_o{child_overlap}"
    parents, children = [], []
    for art in doc.articles:
        groups = pack(atoms_of(art, child_words), parent_max, by_block=True)
        for part, g in enumerate(groups, 1):
            tag = f"بخش {part} از {len(groups)}" if len(groups) > 1 else ""
            ptext = header(doc, art, tag) + "\n" + join(g)
            parent = _record(doc, "parent", config, len(parents), ptext, [_ref(art, _size(g))],
                             parent_id=None, part=part, parts=len(groups), child_ids=[], **_meta(art, g))
            parents.append(parent)
            for cg in pack(g, child_words, overlap=child_overlap):
                first = cg[0]
                sub = first.label if first.label and not first.first else ""
                ctext = header(doc, art, sub) + "\n" + join(cg)
                child = _record(doc, "child", config, len(children), ctext, [_ref(art, _size(cg))],
                                parent_id=parent["id"], **_meta(art, cg))
                parent["child_ids"].append(child["id"])
                children.append(child)
    return parents, children
