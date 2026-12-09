"""Evals of the answers (step 4). Built in parts: the testset checks, the deterministic scores, repeated runs.

    python main.py eval --lint                      # check the testset itself, no model calls
    python main.py eval --lint --testset PATH       # the same for another file (for trying the checks)
    python main.py eval                             # run `ask` on every case, score it, write results/eval_*
    python main.py eval --calibrate                 # the judge against the answers graded by a person (evals/labels.json)
    python main.py eval --repeat 3                  # every case 3 times: pass@1, passed in every run, flaky cases
    python main.py eval --repeat 3 --judge          # + the judge (correct, grounded) on every answer
    python main.py eval --repeat 3 --judge --save-baseline   # remember these numbers as evals/baseline.json
    python main.py eval --repeat 3 --judge --gate   # exit code 1 if the numbers got worse than the baseline (CI)
    python main.py eval --prompt v2                 # the same for another prompt version (prompts/<version>/)
    python main.py eval --model M --price-in X --price-out Y [--no-temperature] [--no-reasoning]
                                                    # another model for this run only (prices: USD per 1M tokens)

A case in evals/testset.json:

    id          "t01", unique
    kind        one of KINDS (below)
    origin      user_blind (written by the user without looking at the chunks) | user | assistant_draft
    question    as a person would type it; no law numbers
    as_of       optional: a year or "today", the same as `ask --as-of`; empty = the rules of `ask` decide
    relevant    chunk ids that hold the answer; citing any one of them is a right source
    forbidden   trap chunk ids: citing one of them is an error (an old edition, a bill instead of the Act)
    must        groups of variants of one fact; the answer must have one variant of every group (checked on the answer)
    evidence    groups of variants that must be in the relevant chunks (checked by lint); defaults to `must`;
                needed when the answer is not in English (`must` is then in the language of the answer)
    reference   the right answer in a sentence or two, for the judge and for people
    note        why this question is here (the trap, the source of the fact)

A `no_answer` case has no `relevant`, `forbidden` and `must`: the system has to say it did not find the answer.
"""

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parent.parent
TESTSET = ROOT / "evals" / "testset.json"
RESULTS = ROOT / "results"
LABELS = [ROOT / "evals" / "labels.json", ROOT / "evals" / "labels_2.json"]   # answers graded by a person, two batches
JUDGE = "judge-v2"                              # prompts/<JUDGE>/correct.txt and grounded.txt; versions: prompts/CHANGELOG.md
DEV_QUESTIONS = ROOT / "evals" / "retrieval_questions.json"   # the questions the search was tuned on: not to be reused

KINDS = {
    "natural": "one fact, asked in everyday words",
    "exact": "a number, a name or a term that must match exactly",
    "multi_source": "the answer needs several chunks or documents",
    "period": "the right edition or period depends on the year (or on 'today')",
    "bill_vs_act": "a bill that was proposed or changed is not the Act that was passed",
    "conflict": "two documents disagree and the answer has to say so",
    "ukrainian": "the question is in Ukrainian, the documents are in English",
    "no_answer": "the corpus has no answer: the system has to say so",
}
ORIGINS = {"user_blind", "user", "assistant_draft"}
KINDS_MIN = 2        # every kind needs at least this many cases, otherwise its number says nothing
CASES_MIN = 20       # the assignment: a testset of 20 questions or more
SAME_QUESTION = 0.7  # share of shared words above which a question counts as one from the dev set
BASELINE = ROOT / "evals" / "baseline.json"
TOLERANCE = 0.05          # the gate allows a metric to get worse by this much (one case of 23 is 0.04; the mean of 3 runs moves less)
# The metrics of the judge move more: it is not deterministic. Measured on 5 independent evaluations of the same code (3 runs each, REPORT 6):
# the spread of the mean of 3 runs is about 0.02 for pass, 0.04 for judge, 0.06 for grounded. A tolerance of about two spreads of the
# difference to the baseline keeps a false alarm below 5 %; a smaller one made the gate fail twice on unchanged code.
TOLERANCE_OF = {"judge": 0.08, "grounded": 0.12}
STABLE = 0.9                   # a case counts as stable in the baseline when it passed in at least this share of the runs
WARN_AT = {"grounded": 0.08}   # a drop this big is printed as a warning, the gate still passes
LOWER_IS_BETTER = {"false_abstain", "trapped", "unlabelled", "errors"}   # for these a rise is the regression
GATE_KEYS = ("pass", "facts", "cited", "abstain", "false_abstain", "context", "trapped", "unlabelled", "judge", "grounded", "errors")
SHORT_VARIANT = 3    # a variant shorter than this (or a number of fewer than 4 digits) matches almost any text


def load_testset(path: Path = TESTSET) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def chunk_texts() -> dict[str, str]:
    """chunk id -> section and text. The section is included: a fact may stand in the title of a clause."""
    from search import load_chunks
    return {c["chunk_id"]: c["section"] + "\n" + c["text"] for c in load_chunks()}


def dev_questions() -> list[str]:
    if not DEV_QUESTIONS.exists():
        return []
    return [q["question"] for q in json.loads(DEV_QUESTIONS.read_text(encoding="utf-8"))["questions"]]


def norm(text: str) -> str:
    """Lower case, one kind of dash, quote and space, so that "£20" and "’" compare the same on both sides."""
    text = text.lower()
    for old, new in (("−", "-"), ("–", "-"), ("—", "-"), ("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("\xa0", " ")):
        text = text.replace(old, new)
    return re.sub(r"\s+", " ", text)


def words(text: str) -> set[str]:
    return set(re.findall(r"\w+", norm(text)))


def overlap(a: str, b: str) -> float:
    """Share of the shorter question's words that the other question has too."""
    wa, wb = words(a), words(b)
    return len(wa & wb) / min(len(wa), len(wb)) if wa and wb else 0.0


# ---------------------------------------------------------------- lint

def check_groups(case_id: str, field: str, groups) -> list[str]:
    """`must` and `evidence` are lists of groups, a group is a non-empty list of non-empty strings."""
    if not isinstance(groups, list) or not groups:
        return [f"{case_id}: `{field}` must be a non-empty list of groups"]
    problems = []
    for group in groups:
        if not isinstance(group, list) or not group or not all(isinstance(v, str) and v.strip() for v in group):
            problems.append(f"{case_id}: a group in `{field}` must be a non-empty list of non-empty strings: {group!r}")
    return problems


def lint(cases: list[dict], chunks: dict[str, str], dev: list[str]) -> list[str]:
    """Problems of the testset itself, one string each. Without them the numbers of the evals cannot be trusted:
    a wrong chunk id or a fact that the document does not say makes a case fail for ever, and then we would
    "fix" the system for a bug that lives in the testset."""
    problems = []

    # whole set: size, duplicates
    if len(cases) < CASES_MIN:
        problems.append(f"testset: {len(cases)} case(s), the assignment needs at least {CASES_MIN}")
    ids = [c.get("id") for c in cases]
    problems += [f"{i}: duplicate id" for i in dict.fromkeys(ids) if ids.count(i) > 1]

    for number, case in enumerate(cases):
        case_id = case.get("id") or f"(case #{number + 1})"

        # fields that every case needs
        missing = [f for f in ("id", "kind", "origin", "question") if not case.get(f)]
        if missing:
            problems.append(f"{case_id}: missing {', '.join(missing)}")
            continue
        if case["kind"] not in KINDS:
            problems.append(f"{case_id}: unknown kind {case['kind']!r} (known: {', '.join(KINDS)})")
            continue
        if case["origin"] not in ORIGINS:
            problems.append(f"{case_id}: unknown origin {case['origin']!r} (known: {', '.join(sorted(ORIGINS))})")
        as_of = case.get("as_of")
        if as_of not in (None, "", "today") and not (isinstance(as_of, int) and 1800 <= as_of <= 2100):
            problems.append(f"{case_id}: `as_of` must be a year or \"today\", not {as_of!r}")

        # the question must not be one of the dev set (the search and the prompts were tuned on those)
        for dev_question in dev:
            if overlap(case["question"], dev_question) >= SAME_QUESTION:
                problems.append(f"{case_id}: too close to a dev question: {dev_question!r}")
                break

        # a question without an answer in the corpus
        if case["kind"] == "no_answer":
            filled = [f for f in ("relevant", "forbidden", "must", "evidence") if case.get(f)]
            if filled:
                problems.append(f"{case_id}: a no_answer case must not have {', '.join(filled)}")
            continue

        # a question with an answer: the right chunks, the traps, the facts
        if not case.get("reference"):
            problems.append(f"{case_id}: missing reference (the judge and the readers need the right answer)")
        relevant, forbidden = case.get("relevant") or [], case.get("forbidden") or []
        if not relevant:
            problems.append(f"{case_id}: `relevant` is empty")
        unknown = [c for c in relevant + forbidden if c not in chunks]
        problems += [f"{case_id}: unknown chunk id {c}" for c in unknown]
        both = [c for c in relevant if c in forbidden]
        problems += [f"{case_id}: {c} is both relevant and forbidden" for c in both]
        if case["kind"] in ("period", "bill_vs_act") and not forbidden:
            problems.append(f"{case_id}: a {case['kind']} case needs `forbidden` (the trap chunks), otherwise it is not a trap")

        problems += check_groups(case_id, "must", case.get("must"))
        evidence = case.get("evidence") or case.get("must")
        if case.get("evidence"):
            problems += check_groups(case_id, "evidence", case["evidence"])
        if unknown or not relevant or not isinstance(evidence, list):
            continue   # the facts cannot be looked for in chunks that are not there

        # every fact must stand in the relevant chunks (one variant of a group is enough)
        text = norm(" ".join(chunks[c] for c in relevant))
        for group in evidence:
            if isinstance(group, list) and not any(norm(v) in text for v in group if isinstance(v, str)):
                problems.append(f"{case_id}: none of {group} is in the relevant chunks")

    # every kind needs enough cases
    counts = {kind: sum(c.get("kind") == kind for c in cases) for kind in KINDS}
    problems += [f"kind {kind}: {n} case(s), need at least {KINDS_MIN}" for kind, n in counts.items() if n < KINDS_MIN]
    return problems


def warnings(cases: list[dict]) -> list[str]:
    """Not errors, but a check that is too easy to pass: a short variant such as "no" or "40" is also found
    in "know" and "140", because the answer is checked by looking for the text."""
    found = []
    for case in cases:
        for group in case.get("must") or []:
            for variant in group if isinstance(group, list) else []:
                text = norm(variant).strip() if isinstance(variant, str) else ""
                # a year such as "1857" is specific enough; "40" is also found in "140"
                if variant and (len(text) < SHORT_VARIANT or (text.isdigit() and len(text) < 4)):
                    found.append(f"{case.get('id')}: variant {variant!r} is short or a short number, it matches too much")
    return found


def summary(cases: list[dict]) -> str:
    kinds = ", ".join(f"{k} {sum(c.get('kind') == k for c in cases)}" for k in KINDS)
    origins = ", ".join(f"{o} {sum(c.get('origin') == o for c in cases)}" for o in sorted(ORIGINS))
    return f"{len(cases)} cases | by kind: {kinds} | by origin: {origins}"


# ---------------------------------------------------------------- deterministic scores

def score(result: dict, case: dict) -> dict:
    """Checks that need no model. `None` = the check does not apply to this case (rate() skips it).

    facts      the answer has one variant of every group of `must`
    cited      one of the cited chunks is in `relevant`
    trapped    one of the cited chunks is in `forbidden` (a stale edition, a bill instead of the Act)
    context    a relevant chunk reached the model: tells a failure of the search from a failure of the answer
    abstain    for a no_answer case: the system said it did not find the answer
    pass       answerable case: facts and cited and not trapped; no_answer case: abstain
    """
    if result.get("error"):    # the call failed or the answer could not be read: never a pass, not even a "right refusal"
        empty = case["kind"] == "no_answer"
        return {"facts": None if empty else False, "cited": None if empty else False, "trapped": None if empty else False,
                "context": None if empty else False, "abstain": False if empty else None, "pass": False}
    if case["kind"] == "no_answer":
        abstain = not result["found"]
        return {"facts": None, "cited": None, "trapped": None, "context": None, "abstain": abstain, "pass": abstain}

    cited_ids = [c["chunk_id"] for c in result["citations"]]
    answer = norm(result["answer"])
    facts = result["found"] and all(any(norm(v) in answer for v in group) for group in case["must"])
    cited = any(c in case["relevant"] for c in cited_ids)
    trapped = any(c in (case.get("forbidden") or []) for c in cited_ids)
    context = any(c in case["relevant"] for c in result["in_context"])
    return {"facts": facts, "cited": cited, "trapped": trapped, "context": context, "abstain": None,
            "pass": facts and cited and not trapped}


def rate(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def unlabelled(found: list[dict]) -> float | None:
    """The share of statements (sentences) of the found answers that have no label [S#]. The first version counted
    answers that had at least one such sentence; it was 1.00 (every answer has an unlabelled opening sentence),
    so it could not show a change."""
    from answer import sentences
    total = sum(len(sentences(r["answer"])) for r in found)
    missing = sum(len(r["check"].get("uncited_statements", [])) for r in found)
    return missing / total if total else None


def aggregate(scores: list[dict], cases: list[dict], results: list[dict]) -> dict:
    """The numbers of one run."""
    answerable = [(r, s) for r, s, c in zip(results, scores, cases) if c["kind"] != "no_answer"]
    found = [r for r in results if r["found"]]
    trap_scores = [s for s, c in zip(scores, cases) if c.get("forbidden")]
    metrics = {
        "pass": rate([s["pass"] for s in scores]),
        "facts": rate([s["facts"] for s in scores]),
        "cited": rate([s["cited"] for s in scores]),
        "abstain": rate([s["abstain"] for s in scores]),
        "false_abstain": rate([not r["found"] for r, _ in answerable]),   # answerable, but the system said "not found"
        "context": rate([s["context"] for s in scores]),
        "trapped": rate([s["trapped"] for s in trap_scores]),             # only cases that have `forbidden`
        "judge": rate([s.get("judge") for s in scores]),                  # share of answers the judge calls correct (None: not judged)
        "grounded": rate([s.get("grounded") for s in scores]),            # share of found answers whose claims are all in the cited sources
        "errors": sum(bool(r.get("error")) for r in results),            # calls that failed or returned an unreadable answer
        "unlabelled": unlabelled(found),                                  # share of statements without [S#]
    }
    kinds = [k for k in KINDS if any(c["kind"] == k for c in cases)]
    metrics["by_kind"] = {k: rate([s["pass"] for s, c in zip(scores, cases) if c["kind"] == k]) for k in kinds}
    metrics["failed"] = [c["id"] for s, c in zip(scores, cases) if not s["pass"]]
    return metrics


def stability(runs: list[list[dict]], cases: list[dict]) -> dict:
    """runs[i][j] = the scores of case j in run i. A case is flaky when it passed in some runs and not in all;
    a case that never passes is a stable failure, a different problem."""
    rates = {c["id"]: sum(run[j]["pass"] for run in runs) / len(runs) for j, c in enumerate(cases)}
    values = list(rates.values())
    return {"pass_at_1": sum(values) / len(values),                   # the average chance to pass at one try
            "pass_all": sum(v == 1 for v in values) / len(values),    # the share of cases that passed in every run
            "pass_any": sum(v > 0 for v in values) / len(values),
            "flaky": [i for i, v in rates.items() if 0 < v < 1],
            "rates": rates}


# ---------------------------------------------------------------- running the system on the testset

def run_system(cases: list[dict], prompt: str | None, model: str | None = None,
               price_in: float | None = None, price_out: float | None = None,
               no_temperature: bool = False, no_reasoning: bool = False) -> tuple[list[dict], dict]:
    """One pass over the testset through the same `ask` the user gets. Returns the results and the setup.
    `model` replaces the model of config.toml for this run only; its prices are needed for the cost."""
    import answer as A
    from dataclasses import replace
    from llm import LLMClient, find_env, load_config
    import search as S

    llm, rag = load_config()
    if model:
        if price_in is None or price_out is None:
            raise SystemExit("--model needs --price-in and --price-out (USD per 1M tokens), otherwise the cost would be 0")
        llm = replace(llm, model=model, price_in_per_1m=price_in, price_out_per_1m=price_out)
    if no_temperature:
        llm = replace(llm, temperature=None)      # the model does not accept the parameter; with require_parameters the call would fail
    if no_reasoning:   # a model that "thinks" spends max_tokens on hidden reasoning and returns an empty answer
        llm = replace(llm, extra_body={**(llm.extra_body or {}), "reasoning": {"enabled": False}})
    if prompt:
        rag = replace(rag, prompt_version=prompt)
    _, sha = A.load_prompt(rag.prompt_version)
    setup = {"model": llm.model, "temperature": llm.temperature, "reasoning": (llm.extra_body or {}).get("reasoning", "model default"),
             "base_url": llm.base_url, "prompt_version": rag.prompt_version, "prompt_sha": sha,
             "retrieval": rag.retrieval, "k": rag.k, "context_budget_tokens": rag.context_budget_tokens,
             "default_as_of": rag.default_as_of}
    print(f"model: {llm.model} via {llm.base_url} | key: {llm.api_key_env} "
          f"({'.env found' if find_env() else '.env NOT found'}) | prompt {rag.prompt_version} ({sha}) | "
          f"search: {rag.retrieval}, k={rag.k}, budget {rag.context_budget_tokens}")
    index = S.Index(S.load_chunks())
    client = LLMClient(llm)
    results = []
    for case in cases:
        chosen = str(case["as_of"]) if case.get("as_of") else None
        try:
            results.append({"id": case["id"], **A.ask(index, client, rag, case["question"], chosen)})
        except Exception as error:   # one broken answer must not stop the whole run: it is a failed case with the reason
            print(f"  {case['id']}: {type(error).__name__}: {str(error)[:100]}")
            results.append({"id": case["id"], "error": f"{type(error).__name__}: {str(error)[:200]}", "question": case["question"],
                            "found": False, "answer": "", "citations": [], "in_context": [], "retrieved": [], "check": {},
                            "as_of": None, "called_model": True, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "seconds": 0})
    return results, setup


def write_report(path: Path, setup: dict, metrics: dict, results: list[dict], scores: list[dict],
                 cases: list[dict], repeat: int, cost: float) -> None:
    """The report for people: the numbers and every case that failed, with what to compare."""
    f = lambda v: "-" if v is None else f"{v:.2f}"
    lines = [f"# Eval report: prompt {setup['prompt_version']} ({setup['prompt_sha']}), model {setup['model']}", "",
             f"{len(cases)} cases, {repeat} run(s), cost ${cost:.4f}. Search: {setup['retrieval']}, k = {setup['k']}. "
             f"The answers below are from the first run.", "", "| metric | value |", "|---|---|"]
    for key in ("pass", "facts", "cited", "abstain", "false_abstain", "context", "trapped", "unlabelled", "judge", "grounded",
                "pass_all", "pass_any"):
        if metrics.get(key) is not None:
            lines.append(f"| {key} | {f(metrics[key])} |")
    if "flaky" in metrics:
        lines += ["", f"Flaky cases (passed in some runs, not in all): {', '.join(metrics['flaky']) or 'none'}"]
    lines += ["", "## By kind", "", "| kind | pass |", "|---|---|"] + [f"| {k} | {f(v)} |" for k, v in metrics["by_kind"].items()]
    lines += ["", "## Cases that failed", ""]
    for r, s, c in zip(results, scores, cases):
        if s["pass"]:
            continue
        lines += [f"### {c['id']} ({c['kind']}, {c['origin']}): {c['question']}", "",
                  f"- answer ({'found' if r['found'] else 'not found'}): {r['answer']}",
                  f"- reference: {c.get('reference') or '(no answer in the corpus)'}",
                  f"- cited: {', '.join(x['chunk_id'] for x in r['citations']) or '-'}",
                  *([f"- ERROR: {r['error']}"] if r.get("error") else []),
                  f"- relevant: {', '.join(c.get('relevant') or []) or '-'}; "
                  f"in the context of the model: {', '.join(r['in_context']) or '-'}",
                  f"- scores: facts {s['facts']}, cited {s['cited']}, trapped {s['trapped']}, context {s['context']}, "
                  f"abstain {s['abstain']}; period {r['as_of'] or 'no limit'}"]
        if "judge" in s:
            lines.append(f"- judge: {'correct' if s['judge'] else 'incorrect'}. {s['judge_reason']}")
        lines.append("")
    if scores and "judge" in scores[0]:
        lines += ["## Where the judge and the checks disagree (first run)", ""]
        for r, s, c in zip(results, scores, cases):
            if bool(s["pass"]) != bool(s["judge"]):
                lines += [f"- **{c['id']}** ({c['kind']}): checks {'pass' if s['pass'] else 'fail'}, judge {'correct' if s['judge'] else 'incorrect'}: {s['judge_reason']}"]
        lines.append("")
        lines += ["## Answers with claims that the cited sources do not support (first run)", ""]
        for r, s, c in zip(results, scores, cases):
            if s.get("unsupported"):
                lines.append(f"- **{c['id']}**: {'; '.join(s['unsupported'])}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- the judge (an LLM grades what string matching cannot)

class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str                                   # the reason comes first: the model explains before it decides
    verdict: Literal["correct", "incorrect"]


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim: str
    supported: bool


class Claims(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claims: list[Claim]


VERDICT_FORMAT = {"type": "json_schema", "json_schema": {"name": "verdict", "strict": True, "schema": Verdict.model_json_schema()}}
CLAIMS_FORMAT = {"type": "json_schema", "json_schema": {"name": "claims", "strict": True, "schema": Claims.model_json_schema()}}


def judge_prompt(name: str) -> str:
    path = ROOT / "prompts" / JUDGE / f"{name}.txt"
    return path.read_text(encoding="utf-8").strip()


def reference_text(case: dict) -> str:
    """What the judge (and the person who labelled the answers) sees as the right answer."""
    return case.get("reference") or "(no answer in the corpus: the system should say that it did not find it)"


class Judge:
    """The model of [judge] in config.toml and the money it has cost."""

    def __init__(self):
        from llm import LLMClient, load_judge_config
        self.client = LLMClient(load_judge_config())
        self.model = self.client.config.model
        self.cost = 0.0

    def ask(self, system: str, user: str, schema: dict) -> str:
        response = self.client.complete([{"role": "system", "content": system}, {"role": "user", "content": user}], schema=schema)
        self.cost += response.cost_usd
        return response.content


def judge_correct(judge: Judge, case: dict, answer: str) -> Verdict:
    """Compares the answer with the reference of the case: the meaning, not the words."""
    user = (f"<question>\n{case['question']}\n</question>\n\n<reference>\n{reference_text(case)}\n</reference>\n\n"
            f"<answer>\n{answer}\n</answer>")
    return Verdict.model_validate_json(judge.ask(judge_prompt("correct"), user, VERDICT_FORMAT))


def judge_grounded(judge: Judge, answer: str, found: bool, sources: list[str]) -> tuple[bool | None, list[str]]:
    """Does the answer say more than the sources it cited? Returns (all claims supported, the claims that are not).
    A "not found" answer claims nothing: None and no call of the model."""
    if not found:
        return None, []
    numbered = "\n\n".join(f"[{number}] {text}" for number, text in enumerate(sources, start=1))
    user = f"<sources>\n{numbered}\n</sources>\n\n<answer>\n{answer}\n</answer>"
    claims = Claims.model_validate_json(judge.ask(judge_prompt("grounded"), user, CLAIMS_FORMAT)).claims
    unsupported = [c.claim for c in claims if not c.supported]
    return len(unsupported) == 0, unsupported


def calibrate(judged: list[bool], human: list[bool], ids: list[str]) -> dict:
    """How far a judge agrees with the person. false_pass = the judge passed what the person failed: it raises
    every number built on it; false_fail = the opposite. All shares are of the number of items."""
    total = len(ids)
    agree = sum(j == h for j, h in zip(judged, human))
    false_pass = sum(j and not h for j, h in zip(judged, human))
    false_fail = sum(h and not j for j, h in zip(judged, human))
    return {"agreement": agree / total, "false_pass": false_pass / total, "false_fail": false_fail / total,
            "items": total, "disagreements": [i for i, j, h in zip(ids, judged, human) if j != h]}


def run_calibration(judge_name: str) -> int:
    """The judge against the labels of a person (evals/labels.json), and the deterministic score for comparison."""
    global JUDGE
    JUDGE = judge_name
    labels = []
    for number, path in enumerate(LABELS, start=1):
        for item in json.loads(path.read_text(encoding="utf-8")):
            labels.append({**item, "batch": number})
    cases = {c["id"]: c for c in load_testset()}
    chunks = chunk_texts()
    judge = Judge()

    for item in labels:
        case = cases[item["case"]]
        verdict = judge_correct(judge, case, item["answer"])
        item["judge_correct"], item["judge_reason"] = verdict.verdict == "correct", verdict.reason
        item["judge_grounded"], item["unsupported"] = judge_grounded(judge, item["answer"], item["found"], [chunks[c] for c in item["cited"]])
        # the deterministic score needs the shape of the result of `ask`
        result = {"found": item["found"], "answer": item["answer"], "citations": [{"chunk_id": c} for c in item["cited"]], "in_context": []}
        item["deterministic"] = score(result, case)["pass"]

    # the numbers for both batches together, and for each batch (the second batch was not used to write the prompts of the judge-v2)
    table = {}
    for label, part in (("all", labels), ("batch 1", [i for i in labels if i["batch"] == 1]), ("batch 2", [i for i in labels if i["batch"] == 2])):
        ids, human = [i["id"] for i in part], [i["correct"] for i in part]
        table[f"deterministic, {label}"] = calibrate([i["deterministic"] for i in part], human, ids)
        table[f"judge correct, {label}"] = calibrate([i["judge_correct"] for i in part], human, ids)
        graded = [i for i in part if i["judge_grounded"] is not None and i["grounded"] is not None]
        if graded:
            table[f"judge grounded, {label}"] = calibrate([i["judge_grounded"] for i in graded], [i["grounded"] for i in graded], [i["id"] for i in graded])
    graded = [i for i in labels if i["judge_grounded"] is not None and i["grounded"] is not None]

    print(f"{len(labels)} answers labelled by a person ({len(graded)} with a found answer and a grounded mark); judge {judge.model}, prompts {JUDGE}\n")
    print(f"{'':<28}{'items':>6}{'agreement':>11}{'false pass':>12}{'false fail':>12}")
    for name, c in table.items():
        print(f"{name:<28}{c['items']:>6}{c['agreement']:>11.2f}{c['false_pass']:>12.2f}{c['false_fail']:>12.2f}")
    by_id = {i["id"]: i for i in labels}
    for name, c in [(n, c) for n, c in table.items() if n.endswith(", all")]:
        print(f"\n{name} disagrees with the person on: {', '.join(c['disagreements']) or 'nothing'}")
        for i in c["disagreements"]:
            it = by_id[i]
            why = {"judge correct, all": it["judge_reason"], "judge grounded, all": "; ".join(it["unsupported"]) or "all claims supported"}.get(name)
            print(f"  {i} [{it['case']}] {it['answer'][:110]!r}\n      person: {it['note']}" + (f"\n      model:  {why}" if why else ""))

    RESULTS.mkdir(exist_ok=True)
    out = {"judge_model": judge.model, "judge_prompts": JUDGE, "cost_usd": round(judge.cost, 5), **{k: v for k, v in table.items()}, "items": labels}
    (RESULTS / f"calibration_{JUDGE}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"\njudge cost ${judge.cost:.4f}; saved results/calibration_{JUDGE}.json")
    return 0


def add_judges(judge: Judge, results: list[dict], scores: list[dict], cases: list[dict], chunks: dict[str, str]) -> None:
    """Adds the verdicts of the judge to the scores of one run (in place)."""
    for r, s, case in zip(results, scores, cases):
        if r.get("error"):                                  # nothing to judge: an unreadable answer is not correct
            s["judge"], s["judge_reason"], s["grounded"], s["unsupported"] = False, r["error"], None, []
            continue
        verdict = judge_correct(judge, case, r["answer"])
        s["judge"], s["judge_reason"] = verdict.verdict == "correct", verdict.reason
        s["grounded"], s["unsupported"] = judge_grounded(judge, r["answer"], r["found"], [chunks[c["chunk_id"]] for c in r["citations"]])


def mean_metrics(per_run: list[dict]) -> dict:
    """The numbers of several runs as one: the mean of every number (None where the judge did not run)."""
    numeric = [k for k, v in per_run[0].items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    mean = {k: rate([run.get(k) for run in per_run]) for k in numeric}
    mean["by_kind"] = {k: rate([run["by_kind"][k] for run in per_run]) for k in per_run[0]["by_kind"]}
    return mean


def gate(metrics: dict, baseline: dict) -> list[str]:
    """Why the run must not pass: a metric that got worse than the baseline by more than the tolerance, and every case
    that passed (almost) always in the baseline and now (almost) never passes. A case that was flaky in the baseline is not
    counted: it would fail the gate by chance. An empty list = the gate is open."""
    failures = []
    for key in GATE_KEYS:
        was, now = baseline["metrics"].get(key), metrics.get(key)
        if was is None or now is None:           # not measured in one of the two runs (for example without --judge): not a failure
            continue
        worse_by = (now - was) if key in LOWER_IS_BETTER else (was - now)
        tolerance = TOLERANCE_OF.get(key, TOLERANCE)
        if worse_by > tolerance + 1e-9:
            failures.append(f"{key}: {was:.2f} -> {now:.2f} (allowed to get worse by {tolerance:.2f})")
    for case_id, was in baseline["rates"].items():
        now = metrics["rates"].get(case_id)
        if now is not None and was >= STABLE and was - now > 0.5:
            failures.append(f"regression: {case_id} passed in {was:.0%} of the runs in the baseline, now in {now:.0%}")
    return failures


def gate_warnings(metrics: dict, baseline: dict) -> list[str]:
    """Drops of the noisy metrics that are too small to fail the gate but worth a look."""
    found = []
    for key, limit in WARN_AT.items():
        was, now = baseline["metrics"].get(key), metrics.get(key)
        if was is not None and now is not None and limit + 1e-9 < was - now <= TOLERANCE_OF.get(key, TOLERANCE) + 1e-9:
            found.append(f"warning: {key} {was:.2f} -> {now:.2f} (within the tolerance {TOLERANCE_OF.get(key, TOLERANCE):.2f}, the metric is noisy)")
    return found


def run(args) -> int:
    global JUDGE
    JUDGE = args.judge_prompt
    path = Path(args.testset) if args.testset else TESTSET
    if not path.exists():
        print(f"no testset at {path}")
        return 1
    if args.calibrate:
        return run_calibration(args.judge_prompt)
    cases = load_testset(path)
    if args.lint:
        problems = lint(cases, chunk_texts(), dev_questions())
        for line in problems + warnings(cases):
            print(line)
        print("\n" + summary(cases))
        print(f"{len(problems)} problem(s), {len(warnings(cases))} warning(s)")
        return 1 if problems else 0

    # the testset must be clean before it is used: a wrong chunk id would make a case fail for ever
    problems = lint(cases, chunk_texts(), dev_questions())
    if problems:
        print("the testset has problems, fix them first (python main.py eval --lint):")
        print("\n".join(problems))
        return 1

    judge = Judge() if args.judge else None
    chunks = chunk_texts() if args.judge else {}
    all_results, all_scores, per_run, setup = [], [], [], {}
    for number in range(args.repeat):
        results, setup = run_system(cases, args.prompt, args.model, args.price_in, args.price_out, args.no_temperature, args.no_reasoning)
        scores = [score(r, c) for r, c in zip(results, cases)]
        if judge:
            add_judges(judge, results, scores, cases, chunks)
        all_results.append(results)
        all_scores.append(scores)
        per_run.append(aggregate(scores, cases, results))
        print(f"run {number + 1}/{args.repeat}: pass {per_run[-1]['pass']:.2f}"
              + (f", judge {per_run[-1]['judge']:.2f}" if judge else ""))
    if judge:
        setup["judge"] = {"model": judge.model, "prompts": JUDGE}

    metrics = mean_metrics(per_run)                  # pass = pass@1: the average chance to pass at one try
    metrics.update(stability(all_scores, cases))     # pass_all, pass_any, flaky, rates (also for one run: 0 or 1)
    metrics["failed"] = [i for i, v in metrics["rates"].items() if v < 1]    # did not pass in every run
    cost = sum(r["cost_usd"] for run_results in all_results for r in run_results)
    judge_cost = judge.cost if judge else 0.0

    RESULTS.mkdir(exist_ok=True)
    # the model is always part of the name of the files: results of different models must not overwrite each other
    model_part = "-" + re.sub(r"[^a-z0-9.]+", "_", setup["model"].lower())
    tag = f"{setup['prompt_version']}{model_part}" + (f"-x{args.repeat}" if args.repeat > 1 else "")
    (RESULTS / f"eval_metrics_{tag}.json").write_text(
        json.dumps({"setup": setup, "cases": len(cases), "repeat": args.repeat, "cost_usd": round(cost, 5),
                    "judge_cost_usd": round(judge_cost, 5), **metrics}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    with open(RESULTS / f"eval_answers_{tag}.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for number, (run_results, run_scores) in enumerate(zip(all_results, all_scores)):
            for r, s in zip(run_results, run_scores):
                f.write(json.dumps({"run": number, **r, "scores": s}, ensure_ascii=False) + "\n")
    write_report(RESULTS / f"eval_report_{tag}.md", setup, metrics, all_results[0], all_scores[0], cases, args.repeat, cost + judge_cost)

    fmt = lambda v: "-" if v is None else f"{v:.2f}"
    print(f"\n{len(cases)} cases, {args.repeat} run(s), bot ${cost:.4f}" + (f", judge ${judge_cost:.4f}" if judge else ""))
    for key in ("pass", "facts", "cited", "abstain", "false_abstain", "context", "trapped", "unlabelled", "judge", "grounded",
                "pass_all", "pass_any"):
        if metrics.get(key) is not None:
            print(f"  {key:<14}{fmt(metrics[key])}")
    if metrics["errors"]:
        print(f"  errors        {metrics['errors']:.1f} per run: calls that failed or were unreadable (counted as failed cases)")
    print("  by kind       " + "  ".join(f"{k} {fmt(v)}" for k, v in metrics["by_kind"].items()))
    print(f"  not in every run  {' '.join(metrics['failed']) or '-'}")
    print(f"  flaky             {' '.join(metrics['flaky']) or '-'}")
    print(f"\nreport: results/eval_report_{tag}.md")

    if args.save_baseline:
        BASELINE.write_text(json.dumps({"setup": setup, "cases": len(cases), "repeat": args.repeat,
                                        "metrics": {k: metrics[k] for k in GATE_KEYS if metrics.get(k) is not None},
                                        "rates": metrics["rates"]}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"baseline saved: evals/baseline.json")
    if args.gate:
        if not BASELINE.exists():
            print("no evals/baseline.json: run with --save-baseline on the version you trust first")
            return 1
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
        failures = gate(metrics, baseline)
        print("\nGATE " + ("FAILED" if failures else "PASSED"))
        for line in failures + gate_warnings(metrics, baseline):
            print(f"  {line}")
        return 1 if failures else 0
    return 0
