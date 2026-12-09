"""The corpus as a list of documents: what is included, what is excluded and why, which files are versions of the
same Act, and which documents are duplicates or near-duplicates of each other.

Only reads data/raw and prints a report. Nothing is written unless you pass --write.

    python src/corpus.py            # the report
    python src/corpus.py --write    # also write data/documents.csv
"""

import argparse
import csv
import hashlib
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import corrections
from ingest import RAW, extract
from metadata import fill_metadata, load_manifest

ROOT = Path(__file__).resolve().parent.parent

DOC_TYPES = {"legislation": "law", "hansard": "debate", "parliament": "article", "wikipedia": "article",
             "tna": "article", "gutenberg": "book", "trove": "newspaper"}
MIN_DEBATE_WORDS = 500        # shorter Hansard records are procedural lines, not debates
SHINGLE = 5                   # words in one shingle for near-duplicate detection
NEAR_DUPLICATE = 0.6          # Jaccard similarity from which two different works count as near-duplicates
                              # (one changed word breaks 5 shingles: 2.5% changed words already give about 0.78)
OVERLAP = 0.1                 # below it two different works share only common phrases


@dataclass
class Document:
    doc_id: str                   # "legislation/1861_offences_against_person__enacted"
    source: str                   # folder of the raw file
    file: str                     # path relative to data/raw
    title: str
    doc_type: str                 # law / debate / article / book / newspaper
    work_id: str                  # one Act = one work; its enacted, latest and original print are versions
    version: str                  # original / enacted / latest, empty for the other sources
    words: int = 0
    text_hash: str = ""           # sha256 of the canonical text: the hash of the document
    url: str = ""                 # origin and licence come from the manifest of the raw files
    licence: str = ""
    retrieved_at: str = ""
    file_sha256: str = ""         # hash of the raw file itself
    date: str = ""                # see metadata.py: published / debated / last edited / retrieved
    date_kind: str = ""
    effective: str = ""           # from which date the text is in force (Acts only)
    effective_kind: str = ""
    language: str = "en"
    access: str = "public"        # who may read it; every document is public for now (a field for filters later)
    included: bool = True
    reason: str = ""              # why the file is excluded
    duplicate_of: str = ""
    related: list = field(default_factory=list)      # (doc_id, similarity, kind)
    text: str = ""
    sections: list = field(default_factory=list, repr=False)   # ingest.Section objects
    corrections: list = field(default_factory=list)            # manual corrections applied to the text (corrections.py)


def canonical(text: str) -> str:
    """The text as the machine compares it: lower case, no punctuation, one space between words."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text)).strip()


def shingles(words: list[str]) -> set[tuple[str, ...]]:
    return {tuple(words[i:i + SHINGLE]) for i in range(max(len(words) - SHINGLE + 1, 1))}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def raw_files() -> list[Path]:
    """The files that can be documents; the original Trove PDF and the line-wrapped copy only prove the origin."""
    files: list[Path] = []
    for path in sorted(RAW.rglob("*")):
        if path.suffix.lower() not in (".html", ".pdf", ".txt"):
            continue
        if path.parent.name == "trove" and not path.stem.endswith("_paragraphs"):
            continue
        files.append(path)
    return files


def describe(path: Path) -> Document:
    source = path.parent.name
    stem = path.stem
    work, _, version = stem.partition("__")
    return Document(
        doc_id=f"{source}/{stem}", source=source, file=path.relative_to(RAW).as_posix(), title="",
        doc_type=DOC_TYPES[source], work_id=f"{source}/{work}" if version else f"{source}/{stem}", version=version)


def scan() -> list[Document]:
    """Extract every file once and decide whether it is a document of the corpus."""
    documents = []
    manifest = load_manifest()
    manual = corrections.load()
    for path in raw_files():
        doc = describe(path)
        result = extract(path)
        doc.corrections = corrections.apply(doc.doc_id, result.sections, manual)
        doc.title, doc.text, doc.words = result.title, result.text, len(result.text.split())
        doc.sections = result.sections
        fill_metadata(doc, result.meta, manifest)
        if doc.source == "parliament" and path.name == "relationships_overview.html":
            doc.included, doc.reason = False, "hub page: teasers of other pages"
        elif doc.source == "hansard" and doc.words < MIN_DEBATE_WORDS:
            doc.included, doc.reason = False, f"procedural record ({doc.words} words)"
        doc.text_hash = hashlib.sha256(canonical(doc.text).encode("utf-8")).hexdigest()
        documents.append(doc)
    unknown = {c.doc for c in manual} - {d.doc_id for d in documents}
    if unknown:
        sys.exit(f"corrections.csv names documents that do not exist: {', '.join(sorted(unknown))}")
    return documents


def find_duplicates(documents: list[Document]) -> None:
    """Exact duplicates by the hash of the canonical text, near-duplicates by 5-word shingles.
    Documents are never deleted: the relation is only written down."""
    included = [d for d in documents if d.included]
    first_with_hash: dict[str, Document] = {}
    for doc in included:
        if doc.text_hash in first_with_hash:
            doc.duplicate_of = first_with_hash[doc.text_hash].doc_id
        else:
            first_with_hash[doc.text_hash] = doc
    sets = {d.doc_id: shingles(canonical(d.text).split()) for d in included}
    for i, a in enumerate(included):
        for b in included[i + 1:]:
            similarity = jaccard(sets[a.doc_id], sets[b.doc_id])
            if similarity < OVERLAP and a.work_id != b.work_id:
                continue
            if a.work_id == b.work_id:
                kind = "version"
            elif similarity >= NEAR_DUPLICATE:
                kind = "near_duplicate"
            else:
                kind = "overlap"
            a.related.append((b.doc_id, round(similarity, 2), kind))
            b.related.append((a.doc_id, round(similarity, 2), kind))


def print_report(documents: list[Document]) -> None:
    included = [d for d in documents if d.included]
    print(f"files read: {len(documents)} | documents in the corpus: {len(included)} | excluded: {len(documents) - len(included)}\n")
    print("excluded:")
    for doc in documents:
        if not doc.included:
            print(f"  {doc.doc_id:<68} {doc.reason}")
    works = {d.work_id for d in included}
    print(f"\nworks (an Act and its versions count once): {len(works)} | files with a version label: "
          f"{sum(bool(d.version) for d in included)}")
    by_type: dict[str, int] = {}
    for doc in included:
        by_type[doc.doc_type] = by_type.get(doc.doc_type, 0) + 1
    print("documents by type:", by_type)
    print("\nexact duplicates:", [(d.doc_id, d.duplicate_of) for d in included if d.duplicate_of] or "none")
    pairs = {}
    for doc in included:
        for other, similarity, kind in doc.related:
            pairs[tuple(sorted((doc.doc_id, other)))] = (similarity, kind)
    print("\nversions of the same Act (similarity of the texts, 5-word shingles):")
    for (a, b), (similarity, kind) in sorted(pairs.items()):
        if kind == "version":
            print(f"  {similarity:>5.2f}  {a.split('/')[-1][:46]:<48} ~ {b.split('/')[-1][:46]}")
    others = sorted(((s, k, a, b) for (a, b), (s, k) in pairs.items() if k != "version"), reverse=True)
    print(f"\nother pairs with shared text (>= {OVERLAP}): {len(others)}; near-duplicates (>= {NEAR_DUPLICATE}): "
          f"{sum(k == 'near_duplicate' for _, k, _, _ in others)}")
    for similarity, kind, a, b in others[:8]:
        print(f"  {similarity:>5.2f} {kind:<15} {a.split('/')[-1][:44]:<46} ~ {b.split('/')[-1][:44]}")


def write_index(documents: list[Document]) -> Path:
    path = ROOT / "data" / "documents.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["doc_id", "file", "title", "doc_type", "work_id", "version", "words", "doc_hash", "url",
                         "licence", "retrieved_at", "date", "date_kind", "effective", "effective_kind", "language",
                         "access", "manual_edits", "status", "reason", "duplicate_of", "related"])
        for d in documents:
            related = "; ".join(f"{other} ({kind} {similarity})" for other, similarity, kind in d.related)
            writer.writerow([d.doc_id, d.file, d.title, d.doc_type, d.work_id, d.version, d.words, d.text_hash, d.url,
                             d.licence, d.retrieved_at, d.date, d.date_kind, d.effective, d.effective_kind, d.language,
                             d.access, len(d.corrections), "included" if d.included else "excluded", d.reason, d.duplicate_of, related])
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="write data/documents.csv")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    documents = scan()
    find_duplicates(documents)
    print_report(documents)
    if args.write:
        print("\nwritten:", write_index(documents))


if __name__ == "__main__":
    main()
