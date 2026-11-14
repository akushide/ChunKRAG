from dataclasses import dataclass, field


@dataclass
class Block:
    """A piece of an article: a paragraph group (optionally under a sub-heading such as
    'تبصره 1' or '23-2') or a table."""
    kind: str                 # "text" | "table"
    label: str = ""           # sub-heading title, "" for the article's own body
    text: str = ""            # text: heading line + body / table: rendered rows (see tables.py)
    table: object = None      # parsed JSON (table blocks only)
    table_id: str = ""
    caption: str = ""


@dataclass
class Article:
    doc_id: str
    chapter_kind: str         # "فصل" | "پیوست" | "" (document preamble)
    chapter_no: int           # 0 when unknown
    chapter: str              # human label, e.g. "فصل چهارم: حقوق و تکالیف"
    number: int               # article number, 0 for a preamble / مقدمه
    name: str                 # "ماده 21" | "مقدمه" | section title
    title: str = ""           # text after the number in the heading, if any
    section: str = ""         # intermediate heading inside an appendix (e.g. "2 — انتقالات")
    section_no: int = 0       # 1-based index of that section inside the chapter, 0 = none
    heading_level: int = 0
    line_no: int = 0
    blocks: list = field(default_factory=list)

    @property
    def uid(self) -> str:
        """Stable id used as the retrieval gold key, e.g. FM/F4/M21, NoFM/P3/M2, FM/P7.2/M1."""
        ch = {"فصل": "F", "پیوست": "P"}.get(self.chapter_kind, "X") + str(self.chapter_no)
        if self.section_no and self.chapter_kind == "پیوست":
            ch += f".{self.section_no}"      # an appendix may hold several sub-regulations, each with its own ماده 1
        return f"{self.doc_id}/{ch}/M{self.number}" + (f"#{self.line_no}" if self.number == 0 else "")

    @property
    def label(self) -> str:
        name = f"{self.name}: {self.title}" if self.title else self.name
        return " | ".join(x for x in (self.chapter, self.section, name) if x)


@dataclass
class Document:
    doc_id: str
    title: str
    articles: list = field(default_factory=list)
    issues: list = field(default_factory=list)     # parser-level findings for the audit
