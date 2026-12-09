"""Metadata of a document: where it came from (url, licence, retrieval time) and which dates it has.

Two date fields, because they answer different questions:
    date       when the text was published, debated or last edited ("date_kind" says which)
    effective  from which date the text is in force (only for Acts; empty for the other sources)

A date is written as YYYY-MM-DD, or as YYYY when only the year is known. Nothing is invented: when a page has no
date of its own, the date of retrieval is used and date_kind says "retrieved".
"""

import csv
import re

from ingest import RAW, read_html

MONTHS = {name: number for number, name in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DAY_MONTH_YEAR = re.compile(r"(\d{1,2})(?:st|nd|rd|th|d)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})")
MONTH_DAY_YEAR = re.compile(r"([A-Za-z]{3,9})\s+(\d{1,2}),\s+(\d{4})")
BRACKETED = re.compile(r"\[[^\]]{4,40}\]")


def iso(year: str, month_name: str, day: str) -> str | None:
    month = MONTHS.get(month_name.lower()[:3])
    return f"{int(year):04d}-{month:02d}-{int(day):02d}" if month else None


def parse_day(text: str) -> str | None:
    """"6th August 1861", "Thursday 4 August 1921", "1 Aug 1921" -> "1861-08-06"; None if there is no readable date."""
    for match in DAY_MONTH_YEAR.finditer(text):
        found = iso(match.group(3), match.group(2), match.group(1))
        if found:
            return found
    return None


def parse_month_first(text: str) -> str | None:
    """"December 18, 2016" -> "2016-12-18" (the format of Project Gutenberg)."""
    for match in MONTH_DAY_YEAR.finditer(text):
        found = iso(match.group(3), match.group(1), match.group(2))
        if found:
            return found
    return None


def load_manifest() -> dict[str, dict]:
    """The rows of both source manifests by file path (relative to data/raw)."""
    rows: dict[str, dict] = {}
    for name in ("manifest_script.csv", "manifest_manual.csv"):
        with open(RAW / name, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row["file"]:
                    rows[row["file"]] = row
    return rows


def page_text(path) -> str:
    return re.sub(r"\s+", " ", read_html(path).get_text(" ", strip=True))


def find_dates(doc, meta: dict, row: dict) -> None:
    """Fill doc.date, doc.date_kind, doc.effective, doc.effective_kind for one document."""
    retrieved = doc.retrieved_at[:10]
    year = doc.doc_id.split("/")[-1][:4]

    if doc.source == "legislation":
        if doc.file.endswith(".html"):
            enacted = parse_day(meta.get("enacted", ""))
        else:                                                 # a scanned print: "[14th August 1885.]" near the start
            brackets = BRACKETED.findall(doc.text[:1500])
            enacted = next((day for day in map(parse_day, brackets) if day), None)
        doc.date, doc.date_kind = (enacted, "royal_assent") if enacted else (year, "year_from_title")
        if doc.version == "latest":                           # the revised text is valid as of the day it was retrieved
            doc.effective, doc.effective_kind = retrieved, "as_of_retrieval"
        else:
            doc.effective, doc.effective_kind = doc.date, doc.date_kind
    elif doc.source == "hansard":
        doc.date, doc.date_kind = parse_day(meta.get("citation", "") + " " + meta.get("date", "")), "debate"
    elif doc.source == "trove":
        doc.date, doc.date_kind = parse_day(row["title"]), "published"
    elif doc.source == "tna" and meta.get("published"):
        doc.date, doc.date_kind = parse_day(meta["published"]), "published"
    elif doc.source == "wikipedia":
        edited = re.search(r"last edited on (\d{1,2} \w+ \d{4})", page_text(RAW / doc.file))
        doc.date, doc.date_kind = (parse_day(edited.group(1)), "last_edited") if edited else (None, "")
    elif doc.source == "gutenberg":
        text = page_text(RAW / doc.file)
        first = re.search(r"First published (\d{4})", text)
        release = re.search(r"Release date\s*:\s*([A-Za-z]+ \d{1,2}, \d{4})", text)
        if first:
            doc.date, doc.date_kind = first.group(1), "first_published"
        elif release:
            doc.date, doc.date_kind = parse_month_first(release.group(1)), "ebook_release"
    if not doc.date:                                           # the page has no date of its own
        doc.date, doc.date_kind = retrieved, "retrieved"


def fill_metadata(doc, meta: dict, manifest: dict[str, dict]) -> None:
    """Add the origin and the dates to a Document (see corpus.Document)."""
    row = manifest[doc.file]
    doc.url, doc.licence, doc.file_sha256 = row["url"], row["licence"], row["sha256"]
    doc.retrieved_at = row["retrieved_at"]
    if not doc.retrieved_at:                                   # a file made from the original (the corrected Trove text)
        stem = row["id"].split("__")[0]
        original = next((r for r in manifest.values() if r["id"] == f"{stem}__original"), None)
        doc.retrieved_at = original["retrieved_at"] if original else ""
    find_dates(doc, meta, row)
