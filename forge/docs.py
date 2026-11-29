"""Load a folder of documents and split them into chunks."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED = {".pdf", ".txt", ".md", ".csv"}


@dataclass
class Document:
    name: str
    path: str
    kind: str                      # pdf | text | csv
    text: str                      # full text (csv: one "col=val; ..." line per row)
    rows: list[dict] = field(default_factory=list)   # csv only
    columns: list[str] = field(default_factory=list)  # csv only

    @property
    def words(self) -> int:
        return len(self.text.split())


@dataclass
class Chunk:
    id: str
    doc: str
    text: str


_UNI = {"\u202f": " ", "\u00a0": " ", "\u2009": " ", "\u2011": "-", "\u2010": "-", "\u2013": "-", "\u2014": "-",
        "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2022": "-"}


def normalize_text(t: str) -> str:
    """PDFs carry typographic characters that break exact matching; fold them to plain ASCII equivalents."""
    for k, v in _UNI.items():
        t = t.replace(k, v)
    return t


def read_pdf(path: Path) -> str:
    from pypdf import PdfReader
    pages = []
    for i, page in enumerate(PdfReader(str(path)).pages, 1):
        pages.append(f"[page {i}]\n{(page.extract_text() or '').strip()}")
    return "\n\n".join(pages)


def load_document(path: Path) -> Document:
    ext = path.suffix.lower()
    if ext == ".pdf":
        return Document(path.name, str(path), "pdf", normalize_text(read_pdf(path)))
    if ext == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = [dict(r) for r in reader]
            cols = list(reader.fieldnames or [])
        lines = ["; ".join(f"{c}={r.get(c, '')}" for c in cols) for r in rows]
        header = f"CSV file {path.name} with columns: {', '.join(cols)}"
        return Document(path.name, str(path), "csv", header + "\n" + "\n".join(lines), rows, cols)
    return Document(path.name, str(path), "text", normalize_text(path.read_text(encoding="utf-8", errors="replace")))


def load_folder(folder: str | Path) -> list[Document]:
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"document folder not found: {folder}")
    docs = [load_document(p) for p in sorted(folder.rglob("*"))
            if p.is_file() and p.suffix.lower() in SUPPORTED]
    docs = [d for d in docs if d.text.strip()]
    if not docs:
        raise ValueError(f"no readable documents (pdf/txt/md/csv) in {folder}")
    return docs


def inventory(docs: list[Document], preview_words: int = 120) -> str:
    """Compact description of the folder, fed to the intake / groundability prompts."""
    out = []
    for d in docs:
        prev = " ".join(d.text.split()[:preview_words])
        extra = f" columns={d.columns} rows={len(d.rows)}" if d.kind == "csv" else ""
        out.append(f"- {d.name} ({d.kind}, {d.words} words){extra}\n  preview: {prev}")
    return "\n".join(out)


# ---------------------------------------------------------------- chunking
def _units(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"\n\s*\n|\n(?=\S+=)", text) if p.strip()]
    return parts or [text]


def _split_long(unit: str, size: int) -> list[str]:
    words = unit.split()
    if len(words) <= size:
        return [unit]
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


def chunk_document(doc: Document, chunk_size: int = 150, overlap: int = 25) -> list[Chunk]:
    """Greedy paragraph packing up to ~chunk_size words, carrying `overlap` words forward.
    chunk_size / overlap are exactly the knobs the optimizer is allowed to turn."""
    units = []
    for u in _units(doc.text):
        units.extend(_split_long(u, chunk_size))
    chunks, cur, cur_w = [], [], 0

    def flush():
        nonlocal cur, cur_w
        if cur:
            chunks.append("\n".join(cur))
        keep, w = [], 0
        for u in reversed(cur):
            n = len(u.split())
            if w + n > overlap:
                break
            keep.insert(0, u)
            w += n
        cur, cur_w = keep, w

    for u in units:
        n = len(u.split())
        if cur and cur_w + n > chunk_size:
            flush()
        cur.append(u)
        cur_w += n
    if cur and (not chunks or "\n".join(cur) != chunks[-1]):
        chunks.append("\n".join(cur))
    return [Chunk(f"{doc.name}#{i}", doc.name, t) for i, t in enumerate(chunks)]


def chunk_documents(docs: list[Document], chunk_size: int = 150, overlap: int = 25) -> list[Chunk]:
    out: list[Chunk] = []
    for d in docs:
        out.extend(chunk_document(d, chunk_size, overlap))
    return out
