"""Manual corrections of the extracted text: data/raw/corrections.csv.

The text layer of a scanned Act can lack words or hold a misread number that no rule of the code can restore. A person
who has looked at the page image writes the correction down in corrections.csv; every run of `python main.py ingest`
applies it after the text is extracted, so the correction survives a new run and the corpus stays reproducible.

One row = one correction:

    doc       doc_id of the document, e.g. legislation/1922_criminal_law_amendment__original
    section   the last heading of the section, e.g. "Section 1" (a heading "Section 4: Title" is matched by "Section 4")
    find      the exact text now in the section; it must occur exactly once
    replace   the text that stands there in the source (may be empty to delete)
    source    what confirms it: the page of the scan, a URL
    date      when it was checked (YYYY-MM-DD)
    split_as  optional: a heading such as "Section 3". The corrected text then starts a NEW section with this heading
              (for a section number the OCR misread, so that two sections were taken for one)

If `find` is missing or occurs more than once, the run stops: the rules of the extraction have changed and the
correction must be checked again, it is never applied to the wrong place.
"""

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

from ingest import Section

ROOT = Path(__file__).resolve().parent.parent
CORRECTIONS_FILE = ROOT / "data" / "raw" / "corrections.csv"
COLUMNS = ["doc", "section", "find", "replace", "source", "date", "split_as"]
REQUIRED = ["doc", "section", "find", "source", "date"]


@dataclass
class Correction:
    doc: str
    section: str
    find: str
    replace: str
    source: str
    date: str
    split_as: str = ""


def load(path: Path = CORRECTIONS_FILE) -> list[Correction]:
    """All corrections of the file; a missing file or a file with only the header means none."""
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            sys.exit(f"{path.name}: columns missing: {', '.join(missing)}")
        rows = [Correction(*(row[c] or "" for c in COLUMNS)) for row in reader if any((v or "").strip() for v in row.values())]
    for number, c in enumerate(rows, start=2):
        for name in REQUIRED:
            if not getattr(c, name).strip():
                sys.exit(f"{path.name}, row {number}: the column '{name}' is empty")
    return rows


def matches(heading: str, section: str) -> bool:
    return heading == section or heading.startswith(section + ":")


def apply(doc_id: str, sections: list, corrections: list[Correction]) -> list[Correction]:
    """Apply the corrections of one document to its sections in place; returns the corrections that were applied."""
    applied: list[Correction] = []
    for c in corrections:
        if c.doc != doc_id:
            continue
        targets = [s for s in sections if s.path and matches(s.path[-1], c.section)]
        if not targets:
            sys.exit(f"correction for {c.doc}: there is no section '{c.section}' (the extraction has changed?)")
        hits = [(s, s.text.count(c.find)) for s in targets if c.find in s.text]
        if sum(n for _, n in hits) != 1:
            found = sum(n for _, n in hits)
            sys.exit(f"correction for {c.doc}, {c.section}: the text to replace occurs {found} times, must be exactly 1: "
                     f"{c.find[:60]!r}")
        section = hits[0][0]
        if c.split_as:
            start = section.text.index(c.find)
            new = Section(path=section.path[:-1] + [c.split_as], text=c.replace + section.text[start + len(c.find):])
            section.text = section.text[:start].rstrip()
            sections.insert(sections.index(section) + 1, new)
        else:
            section.text = section.text.replace(c.find, c.replace, 1)
        applied.append(c)
    return applied


def count_in_chunk(corrections: list[Correction], text: str, headings: list[str]) -> int:
    """How many corrections of the document the chunk holds: its text has the corrected words (or, for a deletion,
    the chunk is a part of the section)."""
    total = 0
    for c in corrections:
        if c.replace:
            total += c.replace in text
        else:
            total += any(matches(h, c.section) for h in headings)
    return total
