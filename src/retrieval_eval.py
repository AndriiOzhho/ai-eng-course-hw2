"""Measure the search: recall@k and MRR of the four configurations on evals/retrieval_questions.json.

    python main.py eval-retrieval

Every question has groups of facts; a group lists the chunks that hold the fact (any one is enough). A question is
FOUND at k if every group has one of its chunks among the first k results. Besides the question level there is a
group level (the share of groups found), because some questions need two chunks.

    recall@k   the share of questions found at k (the question level)
    group@k    the share of fact groups found at k
    MRR        the mean of 1 / rank of the first right chunk (0 if none in the first 10)
    ms         the time of one query, the median of 3 passes over all the questions (the model is already loaded)

The numbers are written to results/search_metrics.md and results/search_runs.json by this code, not by hand.
The search itself is deterministic: the same query gives the same results; only the time changes between passes.
"""

import json
import re
import statistics
import time
from pathlib import Path

import search as S

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "evals" / "retrieval_questions.json"
RESULTS = ROOT / "results"
TOP = 10                    # how many results are read for the ranks
KS = (1, 3, 5, 10)
PASSES = 3                  # passes over all the questions for the time
AS_OF = 1921                # the year of the second run of the questions where the period is not stated


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]


def right_chunks(question: dict, chunks: list[dict], structural: bool) -> list[set]:
    """For every group of facts: the ids of the chunks that hold it.
    Structural chunks: the list written in the question. Fixed-window chunks have other ids, so a chunk of the same
    document that holds the evidence of the group counts."""
    by_id = {c["chunk_id"]: c for c in chunks}
    result = []
    for group in question["groups"]:
        if structural:
            result.append({cid for cid in group["chunks"] if cid in by_id})
        else:
            docs = {cid.split("#")[0] for cid in group["chunks"]}
            rx = re.compile(group["evidence"], re.S)
            result.append({c["chunk_id"] for c in chunks if c["doc_id"] in docs and rx.search(c["text"])})
    return result


def ranks_of(results: list[dict], groups: list[set]) -> list[int | None]:
    """For every group: the rank (from 1) of the first result that belongs to it, or None."""
    ranks: list[int | None] = []
    for group in groups:
        rank = next((i for i, r in enumerate(results, start=1) if r["chunk"]["chunk_id"] in group), None)
        ranks.append(rank)
    return ranks


def evaluate(index: S.Index, chunks: list[dict], questions: list[dict], structural: bool, filters: S.Filters | None = None,
             configs: list[str] | None = None) -> dict:
    """{config: {question id: {"ranks": [...], "first": rank or None, "ms": [..passes..]}}}"""
    configs = configs or S.CONFIGS
    table: dict = {config: {} for config in configs}
    for q in questions:
        groups = right_chunks(q, chunks, structural)
        for config in configs:
            results = index.search(config, q["question"], filters, TOP)
            ranks = ranks_of(results, groups)
            found = [r for r in ranks if r is not None]
            table[config][q["id"]] = {"ranks": ranks, "first": min(found) if found else None, "groups": len(groups),
                                      "right_chunks": [len(g) for g in groups], "top": [r["chunk"]["chunk_id"] for r in results[:5]]}
    return table


def time_search(index: S.Index, questions: list[dict]) -> dict:
    """The time of one query for every configuration: the median of PASSES passes (one pass = all the questions)."""
    index.search("hybrid+rerank", questions[0]["question"])                      # load the models first
    timing = {}
    for config in S.CONFIGS:
        per_pass = []
        for _ in range(PASSES):
            started = time.perf_counter()
            for q in questions:
                index.search(config, q["question"])
            per_pass.append((time.perf_counter() - started) * 1000 / len(questions))
        timing[config] = per_pass
    return timing


def summarize(table: dict, ids: list[str], config: str) -> dict:
    rows = [table[config][i] for i in ids]
    n = len(rows)
    summary = {"questions": n}
    for k in KS:
        summary[f"recall@{k}"] = sum(all(r is not None and r <= k for r in row["ranks"]) for row in rows) / n
    summary["group@5"] = sum(r is not None and r <= 5 for row in rows for r in row["ranks"]) / sum(len(row["ranks"]) for row in rows)
    summary["mrr"] = sum(1 / row["first"] for row in rows if row["first"]) / n
    return summary


def fmt(value: float) -> str:
    return f"{value:.2f}"


def md_table(header: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def rank_cell(row: dict) -> str:
    """The ranks of the groups: '2' for one group, '1 / –' for two groups where the second is not found."""
    cells = ["–" if r is None or r > TOP else str(r) for r in row["ranks"]]
    return " / ".join(cells)


def run(args=None) -> int:
    questions = load_questions()
    main_ids = [q["id"] for q in questions if q["main"]]
    period_ids = [q["id"] for q in questions if q.get("implicit_period") or q.get("as_of")]
    by_id = {q["id"]: q for q in questions}

    runs: dict = {"top": TOP, "as_of": AS_OF}
    timing: dict = {}
    summary: dict = {}
    tables: dict = {}
    for name, filename, structural in (("structural", "chunks.jsonl", True), ("fixed", "chunks_fixed.jsonl", False)):
        chunks = S.load_chunks(filename)
        print(f"== {name} chunks: {len(chunks)}", flush=True)
        index = S.Index(chunks, name=name)
        tables[name] = evaluate(index, chunks, questions, structural)
        summary[name] = {c: summarize(tables[name], main_ids, c) for c in S.CONFIGS}
        if structural:
            tables["structural_as_of"] = {c: {} for c in S.CONFIGS}
            for qid in period_ids:                                  # each question with its own year
                one = evaluate(index, chunks, [by_id[qid]], structural, S.Filters(as_of=by_id[qid].get("as_of", AS_OF)))
                for c in S.CONFIGS:
                    tables["structural_as_of"][c].update(one[c])
            timing = time_search(index, [by_id[i] for i in main_ids])
        print(f"   done: {name}", flush=True)
    runs["tables"] = tables
    runs["timing_ms"] = timing
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "search_runs.json").write_text(json.dumps(runs, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- the report
    out = ["# Search quality", "",
           f"Generated by `python main.py eval-retrieval`. Embeddings `{S.EMBED_MODEL}`, reranker `{S.RERANK_MODEL}`, "
           f"{len(main_ids)} questions in the main result (r15 is in Ukrainian and is shown apart), the first {TOP} results are read.", ""]
    out += ["## Summary: structural chunks", "",
            md_table(["configuration", "recall@1", "recall@3", "recall@5", "recall@10", "group@5", "MRR", "ms / query (median, min–max of 3 passes)"],
                     [[c] + [fmt(summary["structural"][c][k]) for k in ("recall@1", "recall@3", "recall@5", "recall@10", "group@5", "mrr")]
                      + [f"{statistics.median(timing[c]):.0f} ({min(timing[c]):.0f}–{max(timing[c]):.0f})"] for c in S.CONFIGS]),
            "", "`recall@k` is the share of questions found at k (every group of facts has a right chunk in the first k); `group@5` is the share "
                "of fact groups found in the first 5. One question is " + f"{100 / len(main_ids):.1f}" + " points of recall: differences of one or two "
                "questions are not a result.", ""]
    out += ["## Summary: fixed-window chunks (the comparison of the strategies)", "",
            md_table(["configuration", "structural recall@5", "fixed recall@5", "structural MRR", "fixed MRR", "structural group@5", "fixed group@5"],
                     [[c, fmt(summary["structural"][c]["recall@5"]), fmt(summary["fixed"][c]["recall@5"]),
                       fmt(summary["structural"][c]["mrr"]), fmt(summary["fixed"][c]["mrr"]),
                       fmt(summary["structural"][c]["group@5"]), fmt(summary["fixed"][c]["group@5"])] for c in S.CONFIGS]),
            "", "For the fixed-window chunks (other ids) a chunk of the same document that holds the evidence of the group counts as right; "
                "a fact cut by the border of two windows is lost.", ""]
    rows = []
    for q in questions:
        rows.append([q["id"], q["type"] if len(q["type"]) < 28 else q["type"][:26] + "…"]
                    + [rank_cell(tables["structural"][c][q["id"]]) for c in S.CONFIGS])
    out += ["## Per question: rank of the first right chunk (structural chunks)", "",
            "`–` = not in the first 10. Two numbers = two groups of facts (`1 / –`: the first group found at rank 1, the second not found).", "",
            md_table(["id", "type"] + S.CONFIGS, rows), ""]
    rows = []
    for qid in period_ids:
        rows.append([qid, by_id[qid]["question"]] + [f"{rank_cell(tables['structural'][c][qid])} → {rank_cell(tables['structural_as_of'][c][qid])}"
                                                      for c in S.CONFIGS])
    out += [f"## A period in the question: without a filter → with `as_of` (the year of the question; {AS_OF} where the period is not stated)", "",
            md_table(["id", "question"] + S.CONFIGS, rows), ""]
    rows = []
    for q in questions:
        rows.append([q["id"]] + [rank_cell(tables["fixed"][c][q["id"]]) for c in S.CONFIGS])
    out += ["## Per question: fixed-window chunks", "", md_table(["id"] + S.CONFIGS, rows), ""]
    (RESULTS / "search_metrics.md").write_text("\n".join(out), encoding="utf-8")
    print("written: results/search_metrics.md, results/search_runs.json")
    for c in S.CONFIGS:
        s = summary["structural"][c]
        print(f"{c:14} recall@5 {s['recall@5']:.2f}  MRR {s['mrr']:.2f}  group@5 {s['group@5']:.2f}  {statistics.median(timing[c]):.0f} ms")
    return 0


def run_stemming() -> int:
    """The experiment: BM25 and hybrid with the words reduced to stems, against the same without. Both versions of the
    question set (v1 = the first, v2 = four questions rephrased) are measured, because one rephrased question already
    moves a result by one question; the structural chunks only."""
    configs = ["bm25", "bm25+stem", "hybrid", "hybrid+stem", "hybrid+rerank", "hybrid+stem+rerank"]
    chunks = S.load_chunks("chunks.jsonl")
    index = S.Index(chunks)
    sets = {"v1": json.loads((ROOT / "evals" / "retrieval_questions_v1.json").read_text(encoding="utf-8"))["questions"],
            "v2": load_questions()}
    tables = {name: evaluate(index, chunks, qs, True, configs=configs) for name, qs in sets.items()}
    ids = {name: [q["id"] for q in qs if q["main"]] for name, qs in sets.items()}

    out = ["# Experiment: stemming for BM25", "",
           "Generated by `python main.py eval-retrieval --experiment stemming`. The words of the question and of the chunks are reduced "
           "to their stems by the English Snowball stemmer (`prosecuting`, `prosecutions` → `prosecut`); everything else is the same. "
           f"Structural chunks, {len(ids['v2'])} questions in the main result, one question = {100 / len(ids['v2']):.1f} points of recall.", ""]
    rows = []
    for config in configs:
        row = [config]
        for name in ("v1", "v2"):
            s = summarize(tables[name], ids[name], config)
            row += [fmt(s["recall@5"]), fmt(s["recall@10"]), fmt(s["mrr"])]
        rows.append(row)
    out += ["## Summary", "", md_table(["configuration", "v1 recall@5", "v1 recall@10", "v1 MRR", "v2 recall@5", "v2 recall@10", "v2 MRR"], rows), ""]
    for name in ("v1", "v2"):
        rows = []
        for qid in [q["id"] for q in sets[name]]:
            cells = [rank_cell(tables[name][c][qid]) for c in configs]
            if len(set(cells)) > 1:                                    # only the questions where something changes
                rows.append([qid] + cells)
        out += [f"## Questions where the ranks differ between the configurations (set {name})", "",
                md_table(["id"] + configs, rows) if rows else "none", ""]
    (RESULTS / "stemming.md").write_text("\n".join(out), encoding="utf-8")
    (RESULTS / "stemming_runs.json").write_text(json.dumps(tables, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(out[5:]))
    return 0
