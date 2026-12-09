"""Answers with sources: search -> sources in a token budget -> the model -> checks of the citations.

    python main.py ask "Was it legal to have more than one wife in Britain in 1920?"

The steps of one question:
 1. the period: the year of the question, or "today", or the default of config.toml (Acts in force by that year);
 2. the search (src/search.py) with this period as a filter;
 3. the sources S1, S2, ... : the chunks in the order of the search, as many as fit into the token budget;
 4. one call of the model with the system prompt of prompts/<version>/system.txt; the model returns
    {found, answer, citations} and puts a label [S1] after every statement;
 5. the checks by the code: a label that was not given to the model is dropped, an answer without a real citation
    becomes "not found", a statement without a label is reported; the citation (document, section, version, date,
    address) is built by the code from the metadata of the chunk, not written by the model.
If nothing is found or nothing fits the budget, the model is not called at all.
"""

import hashlib
import json
import re
import time
from datetime import datetime, timezone

import tiktoken

import search as S
from llm import ROOT, Answer, LLMClient, LLMConfig, RagConfig, load_config

PROMPTS = ROOT / "prompts"
LOG = ROOT / "output" / "ask_log.jsonl"
ENC = tiktoken.get_encoding("o200k_base")              # the tokenizer of gpt-4o / gpt-4o-mini
NOT_FOUND = {"en": "I could not find this in the documents of the archive.",
             "uk": "У документах архіву цього немає."}

VERSION_LABEL = {"original": "original print", "enacted": "as enacted", "latest": "latest revised version", "": ""}
DATE_LABEL = {"royal_assent": "royal assent", "debate": "debated", "published": "published", "last_edited": "last edited",
              "retrieved": "retrieved", "first_published": "first published", "ebook_release": "ebook released",
              "year_from_title": "year", "as_of_retrieval": "as of retrieval"}
YEAR = re.compile(r"\b(18[5-9]\d|19\d\d|20[0-2]\d)\b")
PRESENT = re.compile(r"\b(today|now|nowadays|currently|still in force|still valid|at present|present day|these days)\b", re.I)


def count_tokens(text: str) -> int:
    return len(ENC.encode(text))


# ---------------------------------------------------------------- the period

def period_for(question: str, default: int | None, chosen: str | None = None) -> tuple[int | None, str]:
    """The year up to which Acts are searched (None = no limit), and where it comes from.
    An explicit choice wins; then a question about the present; then a year named in the question; then the default."""
    if chosen is not None:
        return (None, "chosen: no limit") if chosen.lower() in ("today", "none", "0") else (int(chosen), "chosen")
    if PRESENT.search(question):
        return None, "the question asks about the present: no limit"
    years = [int(y) for y in YEAR.findall(question)]
    if years:
        return max(years), "the question names the year"
    return default, "the question names no period: the default of config.toml"


def period_line(as_of: int | None, why: str) -> str:
    if as_of is None:
        return "Period: no limit; the latest versions of the Acts are included."
    if why.startswith("the question names no period"):
        return (f"Assumed period: the question names no period, so only Acts in force by {as_of} were searched. "
                f"Say this assumption in the answer.")
    return f"Period of the question: {as_of}; only Acts in force by {as_of} were searched."


# ---------------------------------------------------------------- the sources

def date_text(chunk: dict) -> str:
    """The date with its kind: a bare number would be read as the date of the events (see the README)."""
    if chunk["doc_type"] == "law" and chunk["effective"]:
        return f"in force from {chunk['effective']} ({DATE_LABEL.get(chunk['effective_kind'], chunk['effective_kind'])})"
    return f"{DATE_LABEL.get(chunk['date_kind'], chunk['date_kind'])} {chunk['date']}"


def source_header(label: str, chunk: dict) -> str:
    parts = [chunk["section"], VERSION_LABEL.get(chunk["version"], chunk["version"]), date_text(chunk)]
    return f"[{label}] " + " | ".join(p for p in parts if p)


def build_context(hits: list[dict], budget: int) -> tuple[str, dict[str, dict], list[str]]:
    """The sources that fit into `budget` tokens, in the order of the search. A chunk that does not fit is skipped
    (a smaller one after it may still fit) and named in the third result, so it is never lost silently."""
    parts: list[str] = []
    sources: dict[str, dict] = {}
    dropped: list[str] = []
    for hit in hits:
        chunk = hit["chunk"]
        label = f"S{len(sources) + 1}"
        block = f"{source_header(label, chunk)}\n{chunk['text']}"
        if count_tokens("\n\n".join(parts + [block])) > budget:
            dropped.append(chunk["chunk_id"])
            continue
        parts.append(block)
        sources[label] = chunk
    return "\n\n".join(parts), sources, dropped


def citation_of(label: str, chunk: dict) -> dict:
    """What the reader sees: built from the metadata of the chunk, not by the model."""
    return {"label": label, "chunk_id": chunk["chunk_id"], "document": chunk["title"], "section": chunk["section"],
            "version": chunk["version"], "date": date_text(chunk), "url": chunk["url"]}


# ---------------------------------------------------------------- the prompt and the checks

def load_prompt(version: str) -> tuple[str, str]:
    path = PROMPTS / version / "system.txt"
    if not path.exists():
        raise SystemExit(f"prompt not found: prompts/{version}/system.txt")
    raw = path.read_bytes()
    return raw.decode("utf-8").strip(), hashlib.sha256(raw).hexdigest()[:8]


LABEL = re.compile(r"\[(S\d+)\]")


def sentences(text: str) -> list[str]:
    """The statements of an answer: one sentence = one statement (also used by the evals to count them)."""
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def check_answer(ans: Answer, sources: dict) -> tuple[Answer, dict]:
    """Keep only the labels that exist; an answer without a real citation is not an answer.
    Returns the cleaned answer and a report: dropped labels, statements without a label."""
    named = list(dict.fromkeys([c.strip().strip("[]").strip() for c in ans.citations] + LABEL.findall(ans.answer)))
    valid = [label for label in named if label in sources]
    invalid = [label for label in named if label not in sources]
    uncited = [s for s in sentences(ans.answer) if not LABEL.search(s)] if ans.found else []
    found = ans.found and bool(valid)
    cleaned = ans.model_copy(update={"citations": valid, "found": found})
    return cleaned, {"dropped_labels": invalid, "uncited_statements": uncited,
                     "found_without_citation": ans.found and not valid}


def not_found_text(question: str) -> str:
    return NOT_FOUND["uk" if re.search(r"[а-яіїєґ]", question.lower()) else "en"]


# ---------------------------------------------------------------- one question

def ask(index: S.Index, client: LLMClient, rag: RagConfig, question: str, chosen_period: str | None = None,
        retrieval: str | None = None, k: int | None = None, budget: int | None = None) -> dict:
    retrieval = retrieval or rag.retrieval
    k = k or rag.k
    budget = budget or rag.context_budget_tokens
    system, prompt_sha = load_prompt(rag.prompt_version)
    as_of, why = period_for(question, rag.default_as_of, chosen_period)

    started = time.perf_counter()
    hits = index.search(retrieval, question, S.Filters(as_of=as_of), k)
    context, sources, dropped = build_context(hits, budget)
    result = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "question": question,
              "retrieval": retrieval, "k": k, "budget": budget, "as_of": as_of, "period_reason": why,
              "prompt_version": rag.prompt_version, "prompt_sha": prompt_sha, "model": client.config.model,
              "retrieved": [h["chunk"]["chunk_id"] for h in hits], "in_context": [c["chunk_id"] for c in sources.values()],
              "dropped_for_budget": dropped, "context_tokens": count_tokens(context) if context else 0,
              "called_model": False, "found": False, "answer": not_found_text(question), "citations": [],
              "check": {}, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
    if sources:
        user = f"<sources>\n{context}\n</sources>\n\n{period_line(as_of, why)}\n\nQuestion: {question}"
        response = client.complete([{"role": "system", "content": system}, {"role": "user", "content": user}])
        raw = Answer.model_validate_json(response.content)
        cleaned, report = check_answer(raw, sources)
        result.update(called_model=True, raw_answer=raw.model_dump(), check=report,
                      input_tokens=response.input_tokens, output_tokens=response.output_tokens,
                      cost_usd=response.cost_usd, finish_reason=response.finish_reason, attempts=response.attempts)
        result["found"] = cleaned.found
        # an answer that claims to be found but cites nothing real is not shown: the reader gets "not found"
        result["answer"] = not_found_text(question) if report["found_without_citation"] else cleaned.answer
        result["citations"] = [citation_of(label, sources[label]) for label in cleaned.citations]
    result["seconds"] = round(time.perf_counter() - started, 2)
    return result


def log(result: dict) -> None:
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- command line

def run(args) -> int:
    llm, rag = load_config()
    _, sha = load_prompt(rag.prompt_version)
    from llm import find_env
    print(f"model: {llm.model} via {llm.base_url} | key: {llm.api_key_env} "
          f"({'.env found' if find_env() else '.env NOT found'}) | prompt {rag.prompt_version} ({sha}) | "
          f"search: {args.config or rag.retrieval}, k={args.k or rag.k}, context budget {args.budget or rag.context_budget_tokens} tokens")
    chunks = S.load_chunks()
    index = S.Index(chunks)
    client = LLMClient(llm)
    result = ask(index, client, rag, args.query, args.as_of, args.config, args.k, args.budget)
    if args.show_context:
        print("\n" + "\n".join(f"  in context: {cid}" for cid in result["in_context"]))
    print(f"\nperiod: {result['as_of'] or 'no limit'} ({result['period_reason']})")
    print(f"\n{'FOUND' if result['found'] else 'NOT FOUND'}: {result['answer']}")
    if result["citations"]:
        print("\nSources:")
        for c in result["citations"]:
            print(f"  [{c['label']}] {c['section']} | {VERSION_LABEL.get(c['version'], '') or '-'} | {c['date']}\n       {c['url']}")
    check = result["check"]
    if check.get("dropped_labels") or check.get("uncited_statements") or check.get("found_without_citation"):
        print(f"\nchecks: dropped labels {check['dropped_labels']}, statements without a label {len(check['uncited_statements'])}, "
              f"found without a citation: {check['found_without_citation']}")
    if result["dropped_for_budget"]:
        print(f"not in context (budget): {result['dropped_for_budget']}")
    print(f"\n{result['input_tokens']} + {result['output_tokens']} tokens, ${result['cost_usd']:.5f}, {result['seconds']} s"
          + ("" if result["called_model"] else " (the model was not called)"))
    if not args.no_log:
        log(result)
    return 0
