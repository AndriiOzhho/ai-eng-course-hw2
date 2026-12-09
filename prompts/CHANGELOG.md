# Prompt changelog

`prompt_sha` is the first 8 characters of the sha256 of `prompts/<version>/system.txt`; the same hash is written
to every line of the log of the answers. After the first run a version file is not changed: every edit, even a typo,
is a new version.

## v1 - baseline (2026-12-08)

**What it contains:**
- the role (an archive about *The Link* and British law 1857-1967) and the rule "only the sources, nothing from memory";
- the answer is JSON `{found, answer, citations}`; every statement carries a label like `[S1]` (rule 2);
- rule 1: "not found" is an honest answer; a partial answer says what is missing;
- rule 3: how to read the dates of the headers (the kinds `royal assent`, `debated`, `published` against `last edited`,
  `retrieved`) and the versions of an Act (original print, as enacted, latest revised);
- rule 4: the assumed period (Acts in force by a year) is named in the answer; "today" means the latest version;
- rule 5: contradicting sources are both cited (for example the dates of the arrest in the two pages of the National Archives);
- rule 6: numbers and old spelling are copied; garbled words of scanned prints are not;
- rule 7: the language of the question, two to four sentences.

**Why these rules before the first run:** they come from the sources of the corpus (versions of Acts, snapshot dates of web
pages, OCR noise, the known contradictions) and from the observations of the lesson on RAG (a stale value presented as
current; a statement that something is repealed is an answer). They are NOT yet tested on questions: the first results
are measured in the evals (step 4), and a change after that is a new version.

## Judge prompts (prompts/judge-vN/, JUDGE in src/evals.py)

The judge is `openai/gpt-4o-mini` ([judge] of config.toml), the bot is another model. The prompts are calibrated on the answers
graded by a person (`evals/labels.json`): `python main.py eval --calibrate --judge-prompt judge-vN`.
Agreement = the share of answers where the judge and the person say the same; false pass = the judge passed what the person failed.

| prompts | items | correct: agreement / false pass / false fail | grounded: agreement | what changed |
|---|---|---|---|---|
| judge-v1 (2026-12-09) | 16 / 12 | 0.50 / 0.00 / 0.50 | 0.83 | first version, before calibration; adapted from lesson 9 |
| judge-v2 (2026-12-09) | 16 / 12 | see the table below | see below | correct: judge only the key fact of the question, optional details of the reference (background, proposals that did not pass, later laws) may be left out; the rule about disagreeing sources only when the reference says so; a yes/no said in other words counts; a date is wrong only if the reference gives another one for the same thing. grounded: claims only from <answer>, a detail added to a fact is a claim of its own (from lesson 9), remarks about the sources ("the sources do not say") are not claims |

**Calibration on both batches** (24 answers: batch 1 = 16 answers of the bot claude-haiku-5.5, batch 2 = 8 answers of gpt-4o-mini, mostly wrong or partial ones). The judge-v2 prompts were written after the disagreements of batch 1 and before the judge was shown batch 2, so batch 2 is the check on answers that the prompt was not tuned on. The judge is not deterministic even at temperature 0, so every judge was run 4 times (mean, range of the agreement with the person):

| | correct, all 24 | correct, batch 1 (tuned) | correct, batch 2 (not tuned) | false pass | grounded, 19 answers | grounded, batch 2 |
|---|---|---|---|---|---|---|
| deterministic `score` | 0.75 | 0.75 | 0.75 | 0.04 | - | - |
| judge-v1 | 0.52 (0.50-0.54) | 0.45 (0.38-0.50) | 0.65 (0.62-0.75) | 0.00 | 0.60 (0.58-0.63) | 0.14 |
| judge-v2 | 0.73 (0.67-0.79) | 0.69 (0.62-0.75) | 0.81 (0.75-0.88) | 0.00-0.04 | 0.60 (0.58-0.63) | 0.14 |

The grounded prompt changed, the number did not: the disagreements are not about the prompt (see NOTES.md, "Why grounded disagrees").
