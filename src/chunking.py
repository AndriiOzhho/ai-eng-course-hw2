"""Chunking: two strategies are compared on the same documents.

structural   the unit is a section of the document (an article of an Act, a speech, a chapter). A section longer than
             MAX_TOKENS is split at paragraph (then sentence) boundaries; neighbouring sections shorter than
             MIN_TOKENS are joined, each part keeps its heading. Every chunk knows which section(s) it comes from,
             so an answer can cite "document + section".
fixed        a window of FIXED_TOKENS tokens with FIXED_OVERLAP tokens of overlap over the text of the whole
             document, headings and paragraph borders are ignored (the usual baseline).

Sizes are counted in tokens of the embedding model (BAAI/bge-small-en-v1.5, window of 512 tokens). The embedded text
also holds a header "title > section" of up to ~60 tokens, so the body is limited to MAX_TOKENS = 400.

    python src/chunking.py        # the comparison table (nothing is written)
"""

import re
import statistics
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parent.parent

MAX_TOKENS = 400          # body of a chunk; the header before it takes up to ~60 of the 512 tokens of the model
MIN_TOKENS = 60           # a shorter piece is joined with its neighbour
FIXED_TOKENS = 400
FIXED_OVERLAP = 50
SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+(?=[A-Z“\"(\[])")


@lru_cache(maxsize=1)
def tokenizer() -> Tokenizer:
    path = next((ROOT / ".models").rglob("tokenizer.json"), None)
    if path is None:                      # the first run: fastembed downloads the model of the search into .models (about 65 MB)
        import search
        search.embedder()
        path = next((ROOT / ".models").rglob("tokenizer.json"), None)
    if path is None:
        sys.exit("The tokenizer of BAAI/bge-small-en-v1.5 is not in .models and could not be downloaded: check the network.")
    tok = Tokenizer.from_file(str(path))
    tok.no_truncation()
    tok.no_padding()
    return tok


def count_tokens(text: str) -> int:
    return len(tokenizer().encode(text, add_special_tokens=False).ids)


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    section: str                 # "Document title > Heading", the first heading of the chunk
    headings: list[str]          # all headings in the chunk (several when short sections were joined)
    text: str
    n_tokens: int
    part: str = ""               # "2/5" when a long section was split


# ---------------------------------------------------------------- structural chunking

def split_paragraph(paragraph: str) -> list[str]:
    """A paragraph longer than MAX_TOKENS: cut at sentence ends, then, as the last resort, at word borders."""
    pieces: list[str] = []
    current: list[str] = []
    for sentence in SENTENCE_END.split(paragraph):
        candidate = " ".join(current + [sentence])
        if current and count_tokens(candidate) > MAX_TOKENS:
            pieces.append(" ".join(current))
            current = []
        if count_tokens(sentence) > MAX_TOKENS:                  # one very long sentence: split by words
            words = sentence.split()
            step = max(len(words) * MAX_TOKENS // (count_tokens(sentence) + 1), 1)
            for i in range(0, len(words), step):
                pieces.append(" ".join(words[i:i + step]))
        else:
            current.append(sentence)
    if current:
        pieces.append(" ".join(current))
    return pieces


def pack_section(text: str) -> list[str]:
    """The text of one section as pieces of at most MAX_TOKENS: paragraphs are packed together, never cut in half
    unless a single paragraph is too long."""
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    pieces: list[str] = []
    current: list[str] = []
    for paragraph in paragraphs:
        parts = split_paragraph(paragraph) if count_tokens(paragraph) > MAX_TOKENS else [paragraph]
        for part in parts:
            if current and count_tokens("\n\n".join(current + [part])) > MAX_TOKENS:
                pieces.append("\n\n".join(current))
                current = []
            current.append(part)
    if current:
        pieces.append("\n\n".join(current))
    return pieces


def structural_chunks(doc) -> list[Chunk]:
    """Chunks of one document: sections as units, long ones split, short neighbours joined."""
    pieces: list[dict] = []                                      # one piece = a part of one section
    for section in doc.sections:
        heading = section.path[-1] if len(section.path) > 1 else section.path[0]
        texts = pack_section(section.text)
        for number, text in enumerate(texts, 1):
            pieces.append({"heading": heading, "text": text, "tokens": count_tokens(text),
                           "part": f"{number}/{len(texts)}" if len(texts) > 1 else ""})

    chunks: list[Chunk] = []
    group: list[dict] = []

    def close() -> None:
        if not group:
            return
        joined = len(group) > 1
        body = "\n\n".join(f"{p['heading']}: {p['text']}" if joined else p["text"] for p in group)
        headings = []
        for p in group:
            if p["heading"] not in headings:
                headings.append(p["heading"])
        label = doc.title if headings[0] == doc.title else f"{doc.title} > {headings[0]}"   # the lead has no own heading
        chunks.append(Chunk(chunk_id=f"{doc.doc_id}#{len(chunks)}", doc_id=doc.doc_id,
                            section=label, headings=headings, text=body,
                            n_tokens=count_tokens(body), part=group[0]["part"]))
        group.clear()

    for piece in pieces:
        small = piece["tokens"] < MIN_TOKENS
        group_tokens = sum(p["tokens"] for p in group)
        group_small = bool(group) and group_tokens < MIN_TOKENS
        if group and not (group_small or small) or (group and group_tokens + piece["tokens"] > MAX_TOKENS):
            close()
        group.append(piece)
    close()
    return chunks


# ---------------------------------------------------------------- fixed-size chunking (baseline)

def fixed_chunks(doc) -> list[Chunk]:
    """Windows of FIXED_TOKENS tokens with FIXED_OVERLAP of overlap over the whole text of the document."""
    text = "\n\n".join(section.text for section in doc.sections)
    encoding = tokenizer().encode(text, add_special_tokens=False)
    offsets = encoding.offsets
    chunks: list[Chunk] = []
    step = FIXED_TOKENS - FIXED_OVERLAP
    for start in range(0, max(len(offsets) - FIXED_OVERLAP, 1), step):
        end = min(start + FIXED_TOKENS, len(offsets))
        piece = text[offsets[start][0]:offsets[end - 1][1]]
        chunks.append(Chunk(chunk_id=f"{doc.doc_id}#f{len(chunks)}", doc_id=doc.doc_id, section="", headings=[],
                            text=piece, n_tokens=end - start))
        chunks[-1].part = f"{offsets[start][0]}:{offsets[end - 1][1]}"      # character span, used by the statistics
        if end == len(offsets):
            break
    return chunks


# ---------------------------------------------------------------- statistics for the comparison

def section_spans(doc) -> list[tuple[int, int]]:
    """Character spans of the sections inside "\\n\\n".join(section texts), as fixed_chunks sees them."""
    spans, position = [], 0
    for section in doc.sections:
        spans.append((position, position + len(section.text)))
        position += len(section.text) + 2
    return spans


def fixed_stats(doc, chunks: list[Chunk]) -> dict:
    text = "\n\n".join(section.text for section in doc.sections)
    spans = section_spans(doc)
    mid_sentence = mixed = cut_blocks = 0
    for chunk in chunks:
        start, end = map(int, chunk.part.split(":"))
        if start > 0:
            before = text[max(start - 3, 0):start]
            if not (before.endswith("\n\n") or re.search(r"[.!?:;”\"]\s*$", before)):
                mid_sentence += 1                                  # the chunk starts in the middle of a sentence
            line_start = text.rfind("\n", 0, start) + 1
            line = text[line_start:text.find("\n", start) if text.find("\n", start) != -1 else len(text)]
            if start > line_start and (line.startswith("- ") or " | " in line):
                cut_blocks += 1                                    # the boundary is inside a list item or a table row
        touched = [i for i, (a, b) in enumerate(spans) if a < end and b > start]
        mixed += len(touched) > 1                                  # the chunk holds text of two or more sections
    return {"mid_sentence": mid_sentence, "mixed_sections": mixed, "cut_blocks": cut_blocks}


def structural_stats(chunks: list[Chunk]) -> dict:
    return {"mid_sentence": sum(not re.match(r"[A-Z0-9“\"(\[\-—'‘]", c.text) for c in chunks),
            "mixed_sections": sum(len(c.headings) > 1 for c in chunks),     # short sections joined on purpose
            "cut_blocks": 0}


def summarize(chunks: list[Chunk]) -> dict:
    sizes = [c.n_tokens for c in chunks]
    ordered = sorted(sizes)
    return {"chunks": len(chunks), "median": statistics.median(sizes), "mean": round(statistics.mean(sizes)),
            "p90": ordered[min(len(ordered) - 1, int(0.9 * len(ordered)))], "max": max(sizes),
            "over_400": sum(s > MAX_TOKENS for s in sizes), "under_60": sum(s < MIN_TOKENS for s in sizes)}


def main() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from corpus import scan

    sys.stdout.reconfigure(encoding="utf-8")
    documents = [d for d in scan() if d.included]
    structural, fixed = [], []
    fixed_total = {"mid_sentence": 0, "mixed_sections": 0, "cut_blocks": 0}
    for doc in documents:
        structural += structural_chunks(doc)
        pieces = fixed_chunks(doc)
        fixed += pieces
        for key, value in fixed_stats(doc, pieces).items():
            fixed_total[key] += value
    structural_total = structural_stats(structural)
    rows = {"structural": (summarize(structural), structural_total), "fixed 400/50": (summarize(fixed), fixed_total)}
    print(f"documents {len(documents)} | sections {sum(len(d.sections) for d in documents)}\n")
    print(f"{'strategy':<14}{'chunks':>7}{'median':>8}{'mean':>6}{'p90':>6}{'max':>6}{'>400':>6}{'<60':>6}"
          f"{'mid-sentence':>14}{'mixes sections':>16}{'cuts list/table':>17}")
    for name, (stats, extra) in rows.items():
        print(f"{name:<14}{stats['chunks']:>7}{stats['median']:>8.0f}{stats['mean']:>6}{stats['p90']:>6}{stats['max']:>6}"
              f"{stats['over_400']:>6}{stats['under_60']:>6}{extra['mid_sentence']:>14}{extra['mixed_sections']:>16}{extra['cut_blocks']:>17}")


if __name__ == "__main__":
    main()
