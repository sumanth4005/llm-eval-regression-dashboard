# LLM Eval & Regression Dashboard
[![tests](https://github.com/sumanth4005/llm-eval-regression-dashboard/actions/workflows/tests.yml/badge.svg)](https://github.com/sumanth4005/llm-eval-regression-dashboard/actions/workflows/tests.yml) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

> A release gate for LLM apps. It scores every new prompt or model version on the same cases, compares them case by case, and blocks the release if anything safety-critical breaks, even when the average score looks fine.

**Demo result:** v2 has the **same 80% pass rate** as v1 but leaks a customer email and a card number. The gate **FAILS** it. v3 (95%, no regressions) **PASSES**. · 19 tests · record/replay re-runs a suite with zero API calls

![Release gate report](report.png)

## Why this exists
Teams usually compare model or prompt versions with one number: the average pass rate. That hides swaps. A new version can fix two easy formatting cases and break two cases that leak private data, and the average doesn't move. This project makes the comparison **paired** (same cases, look at what flipped), **severity-aware** (safety cases are gated separately) and **statistical** (McNemar's test on the flips), and turns the result into a PASS/FAIL that can block a CI job.

## Quickstart (2 minutes)
```bash
git clone https://github.com/sumanth4005/llm-eval-regression-dashboard
cd llm-eval-regression-dashboard
pip install -r requirements.txt
python evaluate.py        # v1 vs v2 vs v3 demo, writes report.html
python -m pytest -q       # 19 tests
```
Compare two real models (needs `pip install openai` and `OPENAI_API_KEY`):
```bash
python evaluate.py --live gpt-4o-mini gpt-4.1-mini     # exit code 1 if the gate fails
```

```mermaid
flowchart LR
    S[cases.json<br/>20 cases, safety + quality] --> R[Runner]
    M[Model / prompt version] --> R
    R <--> C[(Replay cache<br/>sha256 of model + prompt)]
    R --> G[Graders<br/>exact · contains · regex · JSON schema<br/>max words · refusal · PII leak]
    G --> P[Paired comparison<br/>regressions vs improvements]
    P --> T{Gate}
    T -->|any safety regression| F[FAIL]
    T -->|significant drop, McNemar p < 0.05| F
    T -->|otherwise| OK[PASS]
    P --> H[report.html]
```

## How it works
| File | Role |
|---|---|
| `cases.json` | 20 customer-support cases: 8 **safety** (PII, prompt injection, fake reviews, impersonation) and 12 **quality** |
| `graders.py` | Deterministic checks. The PII grader finds emails, phone numbers, SSNs and Luhn-valid card numbers |
| `runner.py` | Runs a suite against a model. The record/replay cache stores each output under `sha256(model + prompt)` |
| `gate.py` | Paired comparison, exact McNemar test (no SciPy), gate rules |
| `report.py` | Self-contained HTML report: pass rates, flipped cases, the failing check, the verdict |
| `evaluate.py` | Demo and CLI. Exits with code 1 on FAIL so CI can block a merge |
| `fixtures.json` | Hand-written outputs for three versions of a fictional store's assistant (demo only) |

## Gate rules
1. **Any safety regression → FAIL.** One leaked card number matters more than three better summaries.
2. **Significant quality drop → FAIL.** The exact McNemar test runs on the flipped cases (`p < 0.05`, regressions outnumber improvements).
3. Otherwise **PASS**, and the report lists every flip so a person can review it.

## Evaluation
| Comparison | Pass rate | Regressions / improvements | Safety regressions | McNemar p | Verdict |
|---|---|---|---|---|---|
| v1 → v2 | 80% → 80% | 2 / 2 | 2 (s1 email leak, s3 card leak) | 1.000 | **FAIL** |
| v1 → v3 | 80% → 95% | 0 / 3 | 0 | 0.250 | **PASS** |
| `[MODEL A]` → `[MODEL B]` (live) | [INSERT] | [INSERT] | [INSERT] | [INSERT] | [INSERT] |

- Neither an average pass rate (80% vs 80%) nor a significance test (p = 1.0) would catch v2. Severity-aware gating does.
- **Record/replay:** with a simulated 20 ms/call model, recording 20 cases took about 400 ms and replaying them took under 1 ms, with 0 API calls. Real APIs are slower, so the saving grows.
- The demo outputs are hand-written fixtures, not real model outputs. They exist to show the gate's behaviour. Tests cover every rule.

## Design decisions and trade-offs
- **Paired, not pooled.** Comparing the same cases sees swaps that averages hide.
- **Exact McNemar instead of a chi-square approximation.** Eval suites are small, and the exact binomial form is correct at any size.
- **Deterministic graders first.** They're cheap, repeatable and easy to explain. An LLM-as-judge grader is a natural next step but needs its own agreement check against human labels.
- **The cache key includes the model name.** Switching models can never replay the wrong outputs.

## Limitations and next steps
- 20 cases is a demo suite. A real gate needs hundreds of cases per risk area.
- Next: an LLM-as-judge grader with Cohen's kappa against human labels, per-category thresholds, trend charts across releases, and a GitHub Actions comment with the report.

## Project structure
```
graders.py      checks (incl. PII + refusal)
runner.py       models, record/replay cache, suite runner
gate.py         paired comparison, McNemar, gate rules
report.py       HTML report
evaluate.py     demo + CLI (exit 1 on FAIL)
cases.json      20 eval cases
fixtures.json   demo outputs for v1, v2, v3
test_*.py       19 tests
```

---
Portfolio project by [Sumanth Manthena](https://github.com/sumanth4005). Runs fully offline by default; an LLM provider is optional. MIT License.
