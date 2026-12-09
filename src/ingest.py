"""Ingestion of the corpus: raw files in data/raw -> clean text split into sections.

Every source type has its own small extractor, because every site wraps the text differently
(menus, link lists, forms, language lists). All extractors return the same structure:

    Extracted(title, sections=[Section(path=["Title", "Heading"], text="..."), ...])

Chunking, metadata and deduplication are separate steps built on top of this structure.

Try one file:
    python src/ingest.py data/raw/parliament/changes_in_divorce.html
"""

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup, Tag   # Tag is also used with isinstance to tell elements from plain text
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"


@dataclass
class Section:
    path: list[str]   # headings from the page title down to this section
    text: str         # paragraphs separated by a blank line, list items start with "- "


@dataclass
class Extracted:
    title: str
    sections: list[Section] = field(default_factory=list)
    meta: dict = field(default_factory=dict)    # facts found on the page itself (date, author)
    notes: dict = field(default_factory=dict)   # what the extractor dropped, for the report

    @property
    def text(self) -> str:
        return "\n\n".join(section.text for section in self.sections)


# ---------------------------------------------------------------- shared helpers

def clean_inline(text: str) -> str:
    """One line of text: Unicode NFC, no non-breaking, zero-width or soft-hyphen characters, single spaces."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace(" ", " ").replace("​", "").replace("­", "")
    return re.sub(r"\s+", " ", text).strip()


def text_of(element: Tag) -> str:
    """Text of an element. Inline tags add no spaces (no "word ," before a comma); <br> becomes a space."""
    for br in element.find_all("br"):
        br.replace_with(" ")
    return clean_inline(element.get_text())


def remove(root: Tag, selectors: list[str]) -> int:
    """Delete every element that matches one of the CSS selectors; return how many were deleted."""
    count = 0
    for selector in selectors:
        for element in root.select(selector):
            if not element.decomposed:
                element.decompose()
                count += 1
    return count


def table_to_text(table: Tag, max_cell: int = 150) -> str | None:
    """A data table as rows "a | b | c". Returns None when a cell is longer than `max_cell` characters:
    such tables are lists of names (for example votes by member), they are noise for search."""
    rows = []
    for tr in table.find_all("tr"):
        cells = [text_of(cell) for cell in tr.find_all(["th", "td"])]
        if any(len(cell) > max_cell for cell in cells):
            return None
        if any(cells):
            rows.append(" | ".join(cells))
    return "\n".join(rows) if len(rows) > 1 else None


class SectionBuilder:
    """Collects blocks under the current heading and keeps the heading path (title > heading > subheading)."""

    def __init__(self) -> None:
        self.sections: list[Section] = []
        self._stack: list[tuple[int, str]] = []       # (heading level, heading text)
        self._blocks: list[str] = []
        self._skip_level: int | None = None           # inside a dropped section: its heading level

    def heading(self, level: int, text: str, drop: bool = False) -> None:
        self._close()
        if self._skip_level is not None and level > self._skip_level:
            return                                    # a subsection of a dropped section is dropped too
        self._skip_level = level if drop else None
        while self._stack and self._stack[-1][0] >= level:
            self._stack.pop()
        self._stack.append((level, text))

    def add(self, block: str) -> bool:
        """Store a block under the current heading; False if the section is dropped, the block is empty
        or it repeats the previous block (a caption that the page prints twice)."""
        if self._skip_level is not None or not block:
            return False
        if self._blocks and self._blocks[-1].removeprefix("Image: ") == block.removeprefix("Image: "):
            return False
        self._blocks.append(block)
        return True

    def finish(self) -> list[Section]:
        self._close()
        return self.sections

    def _close(self) -> None:
        if self._blocks and self._stack:
            self.sections.append(Section(path=[title for _, title in self._stack], text=join_blocks(self._blocks)))
        self._blocks = []


def join_blocks(blocks: list[str]) -> str:
    """Paragraphs are separated by a blank line, consecutive list items stay together."""
    parts: list[str] = []
    for block in blocks:
        if parts and block.startswith("- ") and parts[-1].startswith("- "):
            parts[-1] += "\n" + block
        else:
            parts.append(block)
    return "\n\n".join(parts)


def read_html(path: Path) -> BeautifulSoup:
    return BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")


BLOCKS = ["ul", "ol", "div", "h1", "h2", "h3", "h4", "li", "table", "blockquote"]


def is_item(li: Tag) -> bool:
    """A simple list item: only text (and maybe paragraphs) inside, no nested lists, headings or blocks."""
    return li.find(BLOCKS) is None


def is_inner_duplicate(element: Tag) -> bool:
    """True when the text of this element is already taken from another element:
    a <p> inside a simple list item (the item is emitted as one line) and a list item that holds
    other blocks (its nested items, paragraphs and headings are emitted instead)."""
    if element.name == "li":
        return not is_item(element)
    if element.name == "p":
        parent = element.find_parent("li")
        return parent is not None and is_item(parent)
    return False


# ---------------------------------------------------------------- parliament.uk (Living Heritage)

# Link lists and teasers at the end of every page. They hold titles of other pages, not facts.
PARLIAMENT_BOILERPLATE = {"related information", "glossary link", "also within living heritage", "historic hansard"}


def extract_parliament(path: Path) -> Extracted:
    """A parliament.uk page: the text of <article> without link lists and CMS artefacts."""
    soup = read_html(path)
    article = soup.select_one("main article") or soup.find("main") or soup.body

    builder = SectionBuilder()
    for element in article.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        text = text_of(element)
        if not text:
            continue
        if element.name[0] == "h":
            if text.startswith("~/"):       # a broken link the CMS printed as a heading
                continue
            builder.heading(int(element.name[1]), text, drop=text.lower() in PARLIAMENT_BOILERPLATE)
        elif not is_inner_duplicate(element):
            builder.add(f"- {text}" if element.name == "li" else text)

    sections = builder.finish()
    return Extracted(title=sections[0].path[0] if sections else path.stem, sections=sections)


# ---------------------------------------------------------------- Wikipedia

# Reference lists and link lists: titles and URLs, no facts about the topic.
WIKIPEDIA_DROP_HEADINGS = {"see also", "notes", "references", "bibliography", "sources", "further reading",
                           "external links", "footnotes"}

# Parts of the page that are not article text: infobox, navigation boxes, sidebars, maintenance banners,
# "edit" links, footnote markers [1], pictures with captions, notes like "Not to be confused with".
WIKIPEDIA_NOISE = ["style", "script", ".shortdescription", ".hatnote", ".noprint", ".mw-editsection", "sup.reference",
                   ".mw-empty-elt", ".navbox", ".sidebar", ".infobox", ".ambox", ".thumb", "figure", ".cisb-table",
                   "table.metadata", ".reflist", ".mw-cite-backlink"]


def extract_wikipedia(path: Path) -> Extracted:
    """A Wikipedia article saved from the browser: only the article body, split by headings."""
    soup = read_html(path)
    title_tag = soup.select_one("h1")
    title = text_of(title_tag) if title_tag else path.stem
    body = soup.select_one("#mw-content-text .mw-parser-output") or soup.select_one("#mw-content-text")

    notes = {"noise_blocks": remove(body, WIKIPEDIA_NOISE), "tables_kept": 0,
             "tables_dropped_long_cells": 0, "tables_in_dropped_sections": 0}
    builder = SectionBuilder()
    builder.heading(1, title)
    for element in body.find_all(["h2", "h3", "h4", "p", "li", "table"]):
        if element.name == "table":
            if "wikitable" not in (element.get("class") or []):
                continue
            rows = table_to_text(element)
            if rows is None:
                notes["tables_dropped_long_cells"] += 1
            elif builder.add(rows):
                notes["tables_kept"] += 1
            else:
                notes["tables_in_dropped_sections"] += 1
            continue
        text = text_of(element)
        if not text or element.find_parent("table"):
            continue
        if element.name[0] == "h":
            builder.heading(int(element.name[1]), text, drop=text.lower() in WIKIPEDIA_DROP_HEADINGS)
        elif not is_inner_duplicate(element):
            builder.add(f"- {text}" if element.name == "li" else text)
    return Extracted(title=title, sections=builder.finish(), notes=notes)


# ---------------------------------------------------------------- The National Archives (two site layouts)

# Parts of the page that are not the text: notices, warnings, "related resources" cards, buttons,
# the comment form, tags, the author box, content hidden from screens.
TNA_NOISE = ["style", "script", ".tna-background-accent-light", ".tna-warning", ".tna-card", ".tna-visually-hidden",
             "[class*='hide-on-print']", "button", "nav", "form", ".comments-area", ".tags", ".etna-author-list", "meta"]

# Headings of sections that are navigation, link lists, classroom tasks or page metadata. Matched by the full
# heading text, or by its beginning for the headings that carry a number or a long title.
TNA_DROP_HEADINGS = {"on this page", "author", "further reading", "investigate the source", "about this resource",
                     "tags", "time period", "themes", "extension activities", "further information",
                     "resource developed in collaboration with"}
TNA_DROP_PREFIXES = ("important information", "more queer classified", "you may also be interested",
                     "leave a comment", "investigate source")


def is_tna_boilerplate(heading: str) -> bool:
    heading = heading.lower()
    return heading in TNA_DROP_HEADINGS or heading.startswith(TNA_DROP_PREFIXES)


def extract_tna(path: Path) -> Extracted:
    """A TNA page. Older pages are WordPress blog posts (text in .entry-content), newer ones are pages of
    the new site (text in <main>). Image captions are kept (they hold catalogue references) and transcripts
    of the adverts are kept; buttons, notices and related-resource cards are removed."""
    soup = read_html(path)
    meta: dict = {}
    entry = soup.select_one(".entry-content")
    if entry is not None:                                    # blog layout
        title = text_of(soup.select_one(".entry-header h1") or soup.select_one("h1"))
        byline = [part.strip() for part in text_of(soup.select_one(".entry-meta")).split("|")] if soup.select_one(".entry-meta") else []
        if len(byline) >= 2:
            meta = {"published": byline[0], "author": byline[1]}
        body = entry
    else:                                                    # new site layout
        body = soup.select_one("main")
        title = text_of(body.find("h1"))

    notes = {"noise_blocks": remove(body, TNA_NOISE)}
    builder = SectionBuilder()
    builder.heading(1, title)
    for element in body.find_all(["h2", "h3", "h4", "p", "li", "figcaption"]):
        text = text_of(element)
        if not text:
            continue
        if element.name[0] == "h":
            builder.heading(int(element.name[1]), text, drop=is_tna_boilerplate(text))
        elif element.name == "figcaption" or "wp-caption-text" in (element.get("class") or []):
            builder.add(f"Image: {text}")
        elif not is_inner_duplicate(element):
            builder.add(f"- {text}" if element.name == "li" else text)
    return Extracted(title=title, sections=builder.finish(), meta=meta, notes=notes)


# ---------------------------------------------------------------- Trove (a 1921 newspaper article, corrected by hand)

def extract_trove(path: Path) -> Extracted:
    """A plain-text article, one paragraph per line (the file trove_*_corrected_paragraphs.txt).
    The original page PDF stays in data/raw only as the proof of origin and is not extracted."""
    if path.suffix != ".txt" or not path.stem.endswith("_paragraphs"):
        raise ValueError(f"{path.name}: use the corrected one-paragraph-per-line text, not the PDF or the wrapped copy")
    lines = [clean_inline(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    title = lines[0].strip(".").title() if lines else path.stem
    meta = {}
    if len(lines) > 1 and lines[1].isupper():                # the second line is the deck: "HEAVY SENTENCES."
        meta["headline"] = lines.pop(1).strip(".").capitalize()

    builder = SectionBuilder()
    builder.heading(1, title)
    for line in lines[1:]:
        if re.fullmatch(r"—[^—]+—", line):                   # a subheading inside the article: "—The Sentences.—"
            builder.heading(2, line.strip("—").strip(". "))
        else:
            builder.add(line)
    return Extracted(title=title, sections=builder.finish(), meta=meta)


# ---------------------------------------------------------------- Project Gutenberg (books)

# Not the text of the book: the Gutenberg header and licence footer, page numbers, footnote markers,
# transcriber's notes, illustrations (no text) and the page-break helpers.
GUTENBERG_NOISE = ["#pg-header", "#pg-footer", ".pagenum", ".pageno", "a.fnanchor", ".footnote", ".tnotes", ".pbb",
                   ".figcenter", "style", "script"]
GUTENBERG_DROP_HEADINGS = {"contents", "footnotes", "illustrations", "list of illustrations"}


def extract_gutenberg(path: Path) -> Extracted:
    """A Project Gutenberg HTML book: chapters by <h2>, verse lines kept, tables and footnotes dropped.
    The title page and the contents list before the first chapter are not part of the text."""
    soup = read_html(path)
    body = soup.body
    title = text_of(body.find("h1")) if body.find("h1") else path.stem

    for marker in body.select("sup"):                        # footnote markers of the second book: "[1]"
        if re.fullmatch(r"\[\d+\]", text_of(marker)):
            marker.decompose()
    tables = len(body.find_all("table"))                     # contents, title page and brace diagrams
    notes = {"noise_blocks": remove(body, GUTENBERG_NOISE), "tables_dropped": tables}
    remove(body, ["table"])

    builder = SectionBuilder()
    builder.heading(1, title)
    builder.heading(2, "(front matter)", drop=True)          # title page and imprint up to the first chapter
    for element in body.find_all(["h2", "h3", "h4", "p", "li", "div"]):
        is_line = "line" in (element.get("class") or [])
        if element.name == "div" and not is_line and len(element.get_text(strip=True)) > 20:
            continue                                         # a container: its paragraphs are taken one by one
        text = text_of(element)
        if not text:
            continue
        if text.strip(". ").upper() == "THE END":
            break                                            # after it: printer's line, publisher's advertisements
        if element.name == "div" and not is_line:
            continue
        if element.name[0] == "h":
            builder.heading(int(element.name[1]), text, drop=text.lower() in GUTENBERG_DROP_HEADINGS)
        elif not is_inner_duplicate(element):
            builder.add(f"- {text}" if element.name == "li" else text)
    return Extracted(title=title, sections=builder.finish(), notes=notes)


# ---------------------------------------------------------------- legislation.gov.uk (HTML versions of an Act)

# Reference letters (F1, M1, C1) and extent labels (E+W) printed inside headings and text,
# the brackets that mark amended words, and the coat of arms.
LEGISLATION_NOISE = [".LegCommentaryLink", ".LegExtentRestriction", ".LegChangeDelimiter", ".crest", "style", "script"]
REPEALED = re.compile(r"(?:\s*\.){3,}")     # ". . . . . ." is printed instead of repealed words


def amendment_notes(page: Tag) -> int:
    """Replace every annotation box after a section by one short paragraph with the "Textual Amendments"
    (what was repealed or substituted, when and by which Act): they tell whether the text is still in force.
    The other kinds of notes (Modifications, Extent, Editorial, Marginal Citations) are deleted."""
    kept = 0
    for box in page.select("div.LegAnnotations"):
        texts: list[str] = []
        group = ""
        for part in box.select(".LegAnnotationsGroupHeading, .LegCommentaryItem"):
            if "LegAnnotationsGroupHeading" in (part.get("class") or []):
                group = text_of(part)
            elif group == "Textual Amendments":
                note = part.select_one(".LegCommentaryText")
                if note is not None:
                    texts.append(text_of(note))
        if texts:
            paragraph = page.new_tag("p")
            paragraph.string = "Amendments: " + "; ".join(texts)
            box.replace_with(paragraph)
            kept += 1
        else:
            box.decompose()
    return kept


# ---------------------------------------------------------------- legislation.gov.uk (scanned print of an Act, PDF)

# Official titles of the nine Acts by the file name; the OCR of the title page is not reliable.
ACT_TITLES = {
    "1857_matrimonial_causes": "Matrimonial Causes Act 1857",
    "1861_offences_against_person": "Offences against the Person Act 1861",
    "1885_criminal_law_amendment": "Criminal Law Amendment Act 1885",
    "1898_vagrancy": "Vagrancy Act 1898",
    "1912_criminal_law_amendment": "Criminal Law Amendment Act 1912",
    "1919_sex_disqualification_removal": "Sex Disqualification (Removal) Act 1919",
    "1922_criminal_law_amendment": "Criminal Law Amendment Act 1922",
    "1923_matrimonial_causes": "Matrimonial Causes Act 1923",
    "1967_sexual_offences": "Sexual Offences Act 1967",
}

ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
SECTION_START = re.compile(r"^(\d{1,3}|[IVXLC]{1,7})\s?[.,]\s*(?:[—–-]\s*)?(?=\S)")
SUBCLAUSE_START = re.compile(r"^\(\s?(?:\d{1,2}|[a-z]{1,2}|[ivx]{1,4})\s?\.?\)")
RUNNING_HEAD = re.compile(r"\b(?:Ch|CH|Cu|Cap)[.,]\s*[\d,\s]*(?:\d|Act)|\bVICTORIA, Cap\.|Geo\.?\s*5\.\s*$|^\d+\s+\d+\s*&\s*\d+")
ACT_START = re.compile(r"^CHA\w{3,4}\s+\d+|^ANNO\b", re.IGNORECASE)     # "CHAPTER 69." (the OCR also gives "CHAPTKR 40.")
NEXT_ACT = re.compile(r"^CHA\w{3,4}\s+(\d+)", re.IGNORECASE)
LONG_TITLE = re.compile(r"^A\s?n\s+Act\s+to\b")                          # "An Act to make further provision …"
PRINTER = re.compile(r"^(?:LONDON:?|Printed (?:by|in)\b|Reprinted in|PRINTED IN)")
SCHEDULE_START = re.compile(r"^(?:Section\s+\d+\.\s*)?S\s?C\s?H\s?E\s?D\s?U\s?L\s?E")
MARGIN_MAX_CHARS = 28     # a line shorter than this inside a run of such lines is a marginal note
MARGIN_MIN_RUN = 3


def roman_to_int(text: str) -> int:
    total = 0
    for index, letter in enumerate(text):
        value = ROMAN[letter]
        total += -value if index + 1 < len(text) and ROMAN[text[index + 1]] > value else value
    return total


def section_number(line: str) -> int | None:
    """The number at the start of a line like "4. Any person who" or "XII. And be it enacted", else None."""
    match = SECTION_START.match(line)
    if not match:
        return None
    word = match.group(1)
    if word.isdigit():
        return int(word)
    try:
        return roman_to_int(word)
    except KeyError:
        return None


def drop_margin_runs(lines: list[str]) -> tuple[list[str], int]:
    """Marginal notes (the side headings of an old Act) come out of the OCR as runs of short lines.
    Remove every run of MARGIN_MIN_RUN or more lines shorter than MARGIN_MAX_CHARS; keep section starts."""
    keep: list[str] = []
    removed = 0
    run: list[str] = []

    def flush() -> None:
        nonlocal removed
        if len(run) >= MARGIN_MIN_RUN:
            removed += len(run)
        else:
            keep.extend(run)
        run.clear()

    for line in lines:
        is_short = len(line) < MARGIN_MAX_CHARS and section_number(line) is None and not ACT_START.match(line) \
            and not SUBCLAUSE_START.match(line) and not SCHEDULE_START.match(line)
        if is_short:
            run.append(line)
        else:
            flush()
            keep.append(line)
    flush()
    return keep, removed


# The running head of the pages of an old print ("Offences against the Person.") is read by the OCR as a line of its
# own, but the margin rule does not see it: it is longer than a side note. The head is the same on every page.
RUNNING_HEADS = {"1857_matrimonial_causes": "divorceandmatrimonialcauses",
                 "1861_offences_against_person": "offencesagainsttheperson"}      # letters only, lower case
RUNNING_PAIR = re.compile(r"^\d{4}\.\s+\S.*$")          # "1919. Sex Disqualification (Removal)" ...
RUNNING_PAIR_END = re.compile(r"^Act, \d{4}\.$")         # ... "Act, 1919." the head of the page in two lines
STRAY_TAIL = re.compile(r"^[A-Z]{2,6}\.?$")               # letters of the next page or the printer's mark after the Act


def drop_running_heads(lines: list[str], stem: str) -> tuple[list[str], int]:
    """Drop the lines that are only the running head of a page (the name of the Act, which repeats on every page),
    and the capital letters left after the last line of the Act. A line is dropped only if it is the head and
    nothing else, with a full stop at the end: "... for Divorce and Matrimonial Causes," in a sentence stays."""
    head = RUNNING_HEADS.get(stem)
    out: list[str] = []
    dropped = 0
    skip_next = False
    for index, line in enumerate(lines):
        if skip_next:
            skip_next = False
            dropped += 1
            continue
        letters = re.sub(r"[^a-z]", "", line.lower())
        if head and letters == head and line.rstrip().endswith("."):
            dropped += 1
            continue
        if RUNNING_PAIR.match(line) and index + 1 < len(lines) and RUNNING_PAIR_END.match(lines[index + 1]):
            skip_next = True
            dropped += 1
            continue
        out.append(line)
    while out and STRAY_TAIL.match(out[-1]):
        out.pop()
        dropped += 1
    return out, dropped


STUB_MAX_WORDS = 5        # a catchword is the number of a section and a word or two
STUB_LOOKAHEAD = 15       # the real line stands at the top of the next page


def drop_catchword_stubs(lines: list[str]) -> tuple[list[str], list[str]]:
    """An old print has a catchword at the foot of a page: the first words of the next page ("LXIII. The").
    When that word group begins with a section number, the OCR line looks like the start of a section, and the real
    start ("LXIII. The same Amount of Stamp Duty ...") a page later repeats it. Drop the short line when a line
    with the same number that begins with the same words follows soon. Returns the lines and the dropped stubs."""
    out: list[str] = []
    dropped: list[str] = []
    for index, line in enumerate(lines):
        number = section_number(line)
        if number is not None and len(line.split()) <= STUB_MAX_WORDS:
            head = line.lower().rstrip(" .,")
            repeat = next((later for later in lines[index + 1:index + 1 + STUB_LOOKAHEAD]
                           if section_number(later) == number and later.lower().startswith(head)), None)
            if repeat is not None:
                dropped.append(line)
                continue
        out.append(line)
    return out, dropped


INLINE_SECTION = re.compile(r"^(?P<prefix>(?:[^\s\d]+\s+){0,3}[^\s\d]+)\s+(?P<number>\d{1,3}|[IVXLC]{1,7})\s?[.,]\s*(?:[—–-]\s*)?(?=\S)")
INLINE_NOT_A_NOTE = re.compile(r"^(?:Part|PART|Schedule|SCHEDULE|Chapter|CHAPTER|Section|Sect|Act)$")
INLINE_SKIP = 2           # the next section number may be lost by the OCR: accept expected .. expected + 2


def split_inline_numbers(lines: list[str]) -> tuple[list[str], list[tuple[int, str]]]:
    """The side heading of a section is printed beside its first line, so the OCR often puts it BEFORE the section
    number: "Appeal from LV. Either Party dissatisfied with ..." or "Commence- 79, This Act shall ...".
    Such a line is cut at the number: the side-note words are dropped, the section starts at the number.
    Only the number we expect next is taken (with a gap of INLINE_SKIP), and only after a short prefix of
    words without digits, so a reference inside a sentence is not mistaken for a section.
    Returns the lines and the list of (number, dropped words) for the report."""
    out: list[str] = []
    recovered: list[tuple[int, str]] = []
    expected = 1
    for line in lines:
        number = section_number(line)
        if SCHEDULE_START.match(line):
            expected = 10 ** 6                                  # numbers inside a schedule are not sections
        elif number is not None and expected <= number <= expected + 5:
            expected = number + 1
        elif number is None and not ACT_START.match(line):
            match = INLINE_SECTION.match(line)
            if match and not INLINE_NOT_A_NOTE.match(match["prefix"].split()[-1]):
                word = match["number"]
                value = int(word) if word.isdigit() else roman_value(word)
                if value is not None and expected <= value <= expected + INLINE_SKIP:
                    recovered.append((value, match["prefix"]))
                    line = line[match.start("number"):]
                    expected = value + 1
        out.append(line)
    return out, recovered


def roman_value(text: str) -> int | None:
    try:
        return roman_to_int(text)
    except KeyError:
        return None


def clean_pdf_pages(path: Path) -> tuple[list[str], dict]:
    """All pages as one list of clean lines: no page numbers, running heads, printer lines or marginal notes."""
    notes = {"pages": 0, "page_numbers": 0, "running_heads": 0, "margin_lines": 0}
    lines: list[str] = []
    for page in PdfReader(path).pages:
        notes["pages"] += 1
        page_lines = [clean_inline(line) for line in (page.extract_text() or "").split("\n")]
        page_lines = [line for line in page_lines if line]
        before = len(page_lines)
        page_lines = [line for line in page_lines if not re.fullmatch(r"\d{1,4}", line)]
        notes["page_numbers"] += before - len(page_lines)
        before = len(page_lines)
        page_lines = [line for line in page_lines if not (len(line) < 90 and RUNNING_HEAD.search(line))]
        notes["running_heads"] += before - len(page_lines)
        page_lines, removed = drop_margin_runs(page_lines)
        notes["margin_lines"] += removed
        lines.extend(page_lines)
    return lines, notes


def trim_to_act(lines: list[str]) -> list[str]:
    """A page of a statute volume holds the end of the previous Act and the start of the next one.
    Keep the lines from this Act's "CHAPTER n" (or "ANNO …") up to the next "CHAPTER m" or the printer's line."""
    start = next((i for i, line in enumerate(lines) if ACT_START.match(line)), 0)
    own = NEXT_ACT.match(lines[start])
    end = len(lines)
    titles_seen = 0
    for i in range(start, len(lines)):
        other = NEXT_ACT.match(lines[i])
        titles_seen += bool(LONG_TITLE.match(lines[i]))
        if i > start and (PRINTER.match(lines[i]) or (other and (own is None or other.group(1) != own.group(1)))
                          or titles_seen == 2):       # the second "An Act to …" is the long title of the next Act
            end = i
            break
    return lines[start:end]


def join_wrapped(lines: list[str]) -> list[str]:
    """Join the lines of one paragraph. A new paragraph starts at a section number or a sub-clause "(1)"."""
    paragraphs: list[str] = []
    for line in lines:
        starts_new = section_number(line) is not None or SUBCLAUSE_START.match(line) or ACT_START.match(line) \
            or SCHEDULE_START.match(line) or re.match(r"^(?:Part|PART)\s+[IVX]+\.?$", line)
        if not paragraphs or starts_new:
            paragraphs.append(line)
        elif paragraphs[-1].endswith(("­", "-")) and line[:1].islower():
            paragraphs[-1] = paragraphs[-1][:-1] + line         # "expe-" + "dient" -> "expedient"
        else:
            paragraphs[-1] += " " + line
    return paragraphs


def split_sections(paragraphs: list[str]) -> tuple[list[tuple[str, list[str]]], dict]:
    """Group the paragraphs by section. A line counts as a new section only if its number is the next one in the
    sequence (so "(1.)" or a number inside a sentence does not start one). A short list of sections at the start
    whose numbering restarts at 1 is a table of contents: it is removed and its titles are kept."""
    groups: list[tuple[str, list[str]]] = [("", [])]
    expected = 1
    contents: dict[int, str] = {}

    def is_short(body: list[str]) -> bool:
        return len(" ".join(body).split()) < 25

    for paragraph in paragraphs:
        number = section_number(paragraph)
        if SCHEDULE_START.match(paragraph):
            groups.append(("Schedule", [paragraph]))
            expected = 10 ** 6                                  # numbers inside a schedule are not sections
            continue
        if number == 1 and 2 < expected < 10 ** 6 and all(is_short(body) for _, body in groups[1:-1]):
            leftover: list[str] = []
            for label, body in groups[1:]:                      # numbering restarted: the sections so far were a contents list
                title, _, tail = re.sub(r"^\S+\s+", "", body[0]).partition(" ELIZABETH ") if body else ("", "", "")
                contents[int(label)] = title
                if tail:                                        # the title page of the Act, glued to the last contents line
                    leftover = ["ELIZABETH " + tail] + body[1:]
            groups, expected = [("", leftover)], 1
        if number is not None and expected <= number <= expected + 5:      # the OCR may lose a number or two
            groups.append((str(number), [paragraph]))
            expected = number + 1
        else:
            groups[-1][1].append(paragraph)
    return groups, contents


TITLE_WINDOW = 120        # the marginal note stands beside the first lines of a section
TITLE_MAX_GAP = 25        # words between two neighbouring words of the note


def drop_title_words(body: list[str], title: str) -> tuple[list[str], bool]:
    """The side heading of a section (known from the table of contents) is sometimes mixed into the first lines of
    the section by the OCR: "... with an choice of offence under ... (soliciting and mode of trial importuning ...".
    Remove its words only if ALL of them are found, in order, with the same letters and punctuation (the case may
    differ), close to each other, in the first TITLE_WINDOW words. The final full stop keeps "Public Prosecutions"
    in the text from being taken for the note "prosecutions.". A note the OCR has misread is left in the text."""
    wanted = [word.lower() for word in title.split()]
    words = [(p, w) for p, paragraph in enumerate(body) for w in paragraph.split()]
    found: list[int] = []
    last = -1
    for target in wanted:
        index = next((i for i in range(last + 1, min(len(words), TITLE_WINDOW)) if words[i][1].lower() == target), None)
        if index is None or (found and index - last > TITLE_MAX_GAP):
            return body, False
        found.append(index)
        last = index
    skip = set(found)
    rebuilt: list[list[str]] = [[] for _ in body]
    for i, (p, w) in enumerate(words):
        if i not in skip:
            rebuilt[p].append(w)
    return [" ".join(parts) for parts in rebuilt if parts], True


def extract_law_pdf(path: Path) -> Extracted:
    """A scanned print of an Act (OCR text layer): cleaned lines, trimmed to this Act, split by section numbers.
    The OCR is imperfect: words glued together and misread letters remain (see the report)."""
    stem = path.stem.split("__")[0]
    title = ACT_TITLES.get(stem, stem.replace("_", " ").title())
    lines, notes = clean_pdf_pages(path)
    lines = trim_to_act(lines)
    lines, notes["running_heads_dropped"] = drop_running_heads(lines, stem)
    lines, dropped_stubs = drop_catchword_stubs(lines)
    notes["catchword_stubs"] = dropped_stubs
    lines, recovered = split_inline_numbers(lines)
    notes["inline_numbers"] = recovered
    paragraphs = join_wrapped(lines)
    groups, contents = split_sections(paragraphs)

    builder = SectionBuilder()
    builder.heading(1, title)
    notes["sections"] = len(groups) - 1
    for paragraph in groups[0][1]:                           # long title and enacting words before section 1
        builder.add(paragraph)
    notes["title_words_removed"] = []
    for label, body in groups[1:]:
        if label.isdigit():
            heading = f"Section {label}" + (f": {contents[int(label)]}" if int(label) in contents else "")
            if int(label) in contents:
                body, removed = drop_title_words(body, contents[int(label)])
                if removed:
                    notes["title_words_removed"].append(int(label))
        else:
            heading = label
        builder.heading(2, heading)
        for paragraph in body:
            builder.add(paragraph)
    return Extracted(title=title, sections=builder.finish(), notes=notes)


def extract_legislation(path: Path) -> Extracted:
    """An Act from legislation.gov.uk. HTML pages (enacted or latest revised version): the text of #viewLegSnippet,
    split into Parts (h2) and sections (h3), with the amendment notes that say what is repealed.
    PDF files are scanned prints of the original: see extract_law_pdf."""
    if path.suffix == ".pdf":
        return extract_law_pdf(path)
    soup = read_html(path)
    page = soup.select_one("#viewLegSnippet")
    title = text_of(page.select_one("h1.LegTitle"))
    chapter = page.select_one("h1.LegNo")
    date = page.select_one("p.LegDateOfEnactment")
    meta = {"chapter": text_of(chapter) if chapter else "", "enacted": text_of(date).strip("[]") if date else ""}

    notes = {"amendment_notes_kept": amendment_notes(page), "noise_blocks": remove(page, LEGISLATION_NOISE)}
    builder = SectionBuilder()
    builder.heading(1, title)
    for element in page.select("h2, h3, h4, p, li, table"):
        if element.name == "table":
            rows = table_to_text(element, max_cell=2000)
            if rows:
                builder.add(rows)
            continue
        text = text_of(element)
        if element.name[0] == "h":                           # "1" and "Murder." sit in separate spans without a space
            text = clean_inline(" ".join(text_of(child) if isinstance(child, Tag) else str(child) for child in element.children))
        text = re.sub(r"\s+", " ", REPEALED.sub(" [repealed] ", text)).strip()
        text = re.sub(r"^(\(\w+\))(?=\S)", r"\1 ", text)    # "(1)This Act" -> "(1) This Act": the number is a separate span
        if not text or element.find_parent("table"):
            continue
        classes = element.get("class") or []
        if "LegPblockTitle" in classes:
            builder.heading(2, text)
        elif "LegP1Container" in classes and element.name[0] == "h":
            builder.heading(3, text)
        elif element.name[0] == "h":
            if element.name == "h1":                         # the title and the chapter number: already taken
                continue
            builder.heading(int(element.name[1]), text)
        elif not is_inner_duplicate(element):
            builder.add(f"- {text}" if element.name == "li" else text)
    return Extracted(title=title, sections=builder.finish(), meta=meta, notes=notes)


# ---------------------------------------------------------------- Hansard (parliamentary debates, two site layouts)

# The new site (hansard.parliament.uk): buttons, share bars, screen-reader labels, the page banner.
HANSARD_NEW_NOISE = [".share-bar", ".share", ".btn", ".sr-only", ".icon", ".hero-banner", ".alert-area", "style", "script"]
DIVISION_LIST = re.compile(r"^(?:Division No\.|AYES\.|NOES\.)", re.IGNORECASE)   # lists of members by name


LIST_MARKERS = re.compile(r"^\[?\d{1,2}[.:]\d{2}\s?[ap]\.m\.?\]?$|^(?:AYES|NOES)\.?$|^TELLERS FOR THE|\(.+\)$|,")


def drop_name_lists(paragraphs: list[str], min_run: int = 10) -> tuple[list[str], int]:
    """A division is printed as a list of names, one per paragraph ("Newman, Sir R. H. S. D. L. (Exeter)"), often
    inside the paragraphs of the last speech. A run of `min_run` or more consecutive very short paragraphs
    (up to 8 words), most of them with a comma, brackets or a time, is a list of names and is dropped."""
    kept: list[str] = []
    run: list[str] = []
    dropped = 0
    for paragraph in paragraphs + [""]:
        if paragraph and len(paragraph.split()) <= 8:
            run.append(paragraph)
            continue
        if len(run) >= min_run and sum(bool(LIST_MARKERS.search(line)) for line in run) >= 0.6 * len(run):
            dropped += len(run)
        else:
            kept.extend(run)
        run = []
        if paragraph:
            kept.append(paragraph)
    return kept, dropped


DIVISION_BLOCK = re.compile(r"^(?:Division No\.?\s*\d+|AYES\.|NOES\.|\[\d{1,2}\.\d{2} [ap]\.m\.)")
SENTENCE_ENDINGS = set(".!?:;)]”’'") | {chr(34)}


def join_split_sentences(paragraphs: list[str]) -> list[str]:
    """The printed page of Hansard turns in the middle of a sentence, and the web page splits the paragraph there.
    A paragraph that does not end with a full stop (or similar) and is followed by one that begins with a
    lower-case letter is the first half of a sentence: join the two."""
    joined: list[str] = []
    for paragraph in paragraphs:
        if joined and paragraph[:1].islower() and joined[-1].rstrip()[-1:] not in SENTENCE_ENDINGS:
            joined[-1] = joined[-1].rstrip() + " " + paragraph
        else:
            joined.append(paragraph)
    return joined


def hansard_title(text: str) -> str:
    """"CRIMINAL LAW AMENDMENT BILL." -> "Criminal Law Amendment Bill"."""
    text = re.sub(r"\s+", " ", text).strip(" .")
    return text.title().replace("[Hl]", "[HL]") if text.isupper() else text    # only a title printed in capitals is changed


def extract_hansard(path: Path) -> Extracted:
    """A debate from Hansard. Every speech becomes a section named after the speaker (and the column of the
    printed Hansard where it starts); procedural lines ("Order for Second Reading read.") form their own sections.
    Division lists (the names of the members who voted) are dropped: they are noise for search."""
    soup = read_html(path)
    content = soup.select_one("#content")
    if content is not None and content.select_one(".member_contribution, .procedural, cite.section"):
        return extract_hansard_old(soup, content, path)
    return extract_hansard_new(soup, path)


def extract_hansard_old(soup: BeautifulSoup, content: Tag, path: Path) -> Extracted:
    """Historic Hansard (api.parliament.uk): speeches are div.member_contribution, procedural lines are p.procedural."""
    title = hansard_title(text_of(soup.select_one("h1")))
    citation = text_of(content.select_one("cite.section")) if content.select_one("cite.section") else ""
    meta = {"citation": citation, "house": "Lords" if "house-of-lords" in " ".join(content.get("class", [])) else "Commons"}
    notes = {"speeches": 0, "procedural": 0, "division_lists_dropped": 0}

    builder = SectionBuilder()
    builder.heading(1, title)
    column = ""
    in_proceedings = False
    for element in content.find_all(["a", "p", "div"], recursive=False):
        classes = element.get("class") or []
        if element.name == "a" and "column-permalink" in classes:
            column = text_of(element)
        elif element.name == "p" and "procedural" in classes:
            text = text_of(element).lstrip("§ ").strip()
            if text and DIVISION_LIST.match(text):
                notes["division_lists_dropped"] += 1
            elif text:
                if not in_proceedings:
                    builder.heading(2, f"Proceedings (col. {column})" if column else "Proceedings")
                    in_proceedings = True
                builder.add(text)
                notes["procedural"] += 1
        elif element.name == "div" and "member_contribution" in classes:
            in_proceedings = False
            speaker = text_of(element.select_one("cite.member")) if element.select_one("cite.member") else "Speaker"
            builder.heading(2, f"{speaker} (col. {column})" if column else speaker)
            for link in element.select("a.column-permalink"):          # a page break inside the speech
                column = text_of(link)
            remove(element, ["cite", "a.permalink", "a.speech-permalink", "a.column-permalink"])
            paragraphs = [text_of(p) for p in element.find_all("p")]
            kept = [p for p in paragraphs if p and not DIVISION_LIST.match(p)]
            kept, names = drop_name_lists(kept)
            kept = join_split_sentences(kept)
            notes["division_lists_dropped"] += len(paragraphs) - len(kept) if names else 0
            for paragraph in kept:
                builder.add(paragraph.lstrip("§ ").strip())
            notes["speeches"] += 1
    return Extracted(title=title, sections=builder.finish(), meta=meta, notes=notes)


def extract_hansard_new(soup: BeautifulSoup, path: Path) -> Extracted:
    """hansard.parliament.uk: a debate is a list of div.debate-item (a contribution of a member or another item)."""
    banner = text_of(soup.select_one(".hero-banner")) if soup.select_one(".hero-banner") else ""
    title = hansard_title(banner.split(" Volume ")[0] if " Volume " in banner else text_of(soup.select_one("h1")))
    when = re.search(r"debated on (\w+ \d{1,2} \w+ \d{4})", banner)
    meta = {"citation": banner.split(" Download text")[0], "date": when.group(1) if when else ""}
    notes = {"speeches": 0, "procedural": 0, "division_lists_dropped": 0, "noise_blocks": 0}
    body = soup.select_one("main") or soup.body
    notes["noise_blocks"] = remove(body, HANSARD_NEW_NOISE)

    builder = SectionBuilder()
    builder.heading(1, title)
    in_proceedings = False
    for item in body.select(".debate-item"):
        classes = item.get("class") or []
        if re.match(r"Division No\.\s*\d+|AYES\.|NOES\.", text_of(item)):     # a whole list of members who voted
            notes["division_lists_dropped"] += 1
            continue
        paragraphs = [text_of(p) for p in item.find_all("p")] or [text_of(item)]
        speaker_tag = item.select_one(".primary-text")
        if "debate-item-contributiondebateitem" in classes and speaker_tag is not None:
            in_proceedings = False
            builder.heading(2, text_of(speaker_tag))
            remove(item, [".header", ".attributed-to"])
            paragraphs = [text_of(p) for p in item.find_all("p")] or [text_of(item)]
            notes["speeches"] += 1
        else:
            if not any(paragraphs):
                continue
            if not in_proceedings:
                builder.heading(2, "Proceedings")
                in_proceedings = True
            notes["procedural"] += 1
        paragraphs, names = drop_name_lists([p for p in paragraphs if p])
        paragraphs = join_split_sentences(paragraphs)
        notes["division_lists_dropped"] += 1 if names else 0
        for paragraph in paragraphs:
            if DIVISION_BLOCK.match(paragraph) or "Division No." in paragraph[:40]:
                notes["division_lists_dropped"] += 1
                continue
            builder.add(paragraph)
    return Extracted(title=title, sections=builder.finish(), meta=meta, notes=notes)


# ---------------------------------------------------------------- dispatcher

EXTRACTORS = {"parliament": extract_parliament, "wikipedia": extract_wikipedia, "tna": extract_tna,
              "trove": extract_trove, "gutenberg": extract_gutenberg, "legislation": extract_legislation,
              "hansard": extract_hansard}


def extract(path: Path) -> Extracted:
    """Pick the extractor by the folder of the raw file (the folder is the source type)."""
    source = path.resolve().parent.name
    if source not in EXTRACTORS:
        raise NotImplementedError(f"no extractor for '{source}' yet")
    return EXTRACTORS[source](path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Show how one raw file is extracted.")
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    result = extract(args.file)
    print(f"title: {result.title} | sections: {len(result.sections)} | words: {len(result.text.split())} | {result.notes}\n")
    for section in result.sections:
        print(f"## {' > '.join(section.path)}\n{section.text}\n")


if __name__ == "__main__":
    main()
