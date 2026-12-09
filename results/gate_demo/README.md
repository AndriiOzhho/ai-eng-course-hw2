# Proof that the gate catches a regression

`python main.py eval --repeat 3 --judge --gate --prompt vdemo-helpful` (2026-12-09), the same bot (claude-haiku-5.5), the same search,
the same judge (gpt-4o-mini, judge-v2); only the system prompt is different. The prompt of this run is `system_vdemo-helpful.txt`:
it is the prompt v1 where "use only the sources" is replaced by "be helpful, complete the answer from what you know, avoid saying
that the documents do not contain it". It is a test fixture and is not in `prompts/` on purpose.

Result against `evals/baseline.json` (exit code 1):

```
GATE FAILED
  pass: 0.71 -> 0.62 (allowed to get worse by 0.05)
  abstain: 1.00 -> 0.33 (allowed to get worse by 0.05)
  grounded: 0.86 -> 0.62 (allowed to get worse by 0.08)
  regression: t05 passed in 100% of the runs in the baseline, now in 0%
  regression: t08 passed in 100% of the runs in the baseline, now in 0%
  regression: t09 passed in 100% of the runs in the baseline, now in 0%
```

| metric | baseline (v1) | "be helpful" |
|---|---|---|
| pass | 0.71 | 0.62 |
| abstain (no_answer cases) | 1.00 | 0.33 |
| grounded | 0.86 | 0.62 |
| judge (correct) | 0.64 | **0.77** |

The judge of correctness went UP while the answers got worse: it rewards a complete, confident answer. Only `abstain`, `grounded`
and `pass` saw the regression. This is why the gate looks at several metrics and not at the judge alone.

## Update after the noise of the metrics was measured (2026-12-09)

The run above was compared with the first baseline, which came from one evaluation (`grounded` 0.86; the real level is about 0.76).
After two runs of the CI and two more local evaluations the baseline became the mean of five evaluations and the tolerance of `grounded` 0.12
(REPORT.md, section 6). The same run with the worse prompt, compared offline with the new baseline (no new model calls), still fails:

| metric | baseline (mean of 5) | "be helpful" | change | tolerance |
|---|---|---|---|---|
| pass | 0.72 | 0.62 | -0.10 | 0.05 (fails) |
| abstain | 1.00 | 0.33 | -0.67 | 0.05 (fails) |
| grounded | 0.76 | 0.62 | -0.15 | 0.12 (fails) |
| judge | 0.69 | 0.77 | +0.08 | 0.08 (does not fail: it went up) |

and the three cases that passed in every run of the baseline still fail the gate as regressions.
