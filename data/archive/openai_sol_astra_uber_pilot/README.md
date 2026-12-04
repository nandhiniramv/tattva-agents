# Archived: Uber pilot (`MDUYSMJmi8A`) on `openai/gpt-6.2-sol` + `gpt-6.2-astra`

> **Archived.** These runs used the OpenAI pair until the project hit its spend limit (`429`) mid-run in `v6`. Tattva then switched to `anthropic/claude-sonnet-5-5` (generator) + `anthropic/claude-opus-5-5` (judge); current pilot results live in [`data/pilots/`](../../pilots/).

**Scope:** Single-video pilot ([*Uber’s AI infra, from the inside*](https://www.youtube.com/watch?v=MDUYSMJmi8A), `MDUYSMJmi8A`). Kept **separate from the 10-video benchmark** under [`data/benchmarks/`](../../benchmarks/).

- [`annotation.json`](../../pilots/MDUYSMJmi8A/annotation.json) — 9 fixed, source-annotated reference key ideas (`VideoAnnotation` JSON) for `tattva-coverage score`.
- [`manifest.json`](manifest.json) — Machine-readable index of all 6 pilot runs, configurations, status (`completed` vs. `incomplete`), present artifacts, and missing legacy files.

## Pilot Runs

| Run Directory | Status | Mode & Configuration | Prompts (`gen / judge`) | Coverage Reference | Missing Legacy Artifacts |
|---|---|---|---|---|---|
| [`runs/v2_0_langsmith_test`](runs/v2_0_langsmith_test) | `completed` | `verified`, pre-detail | `2.0 / 1.0` | `6/9` (`66.7%`) judge-scored | `MDUYSMJmi8A.verified.json`, `run_metadata.json` |
| [`runs/v2_0_langsmith_test_v2`](runs/v2_0_langsmith_test_v2) | `completed` | `verified`, `standard` | `2.0 / 1.0` | Not measured | `MDUYSMJmi8A.verified.json`, `run_metadata.json` |
| [`runs/v4_concise`](runs/v4_concise) | `completed` | `ab`, `concise` (`budget=2600, group=5`) | `2.1 / 2.0` | `5/9` (`55.6%`) Pipeline B judge-scored *(Baseline A unmeasured)* | `MDUYSMJmi8A.baseline_a.json`, `MDUYSMJmi8A.verified.json`, `run_metadata.json` |
| [`runs/v4_standard`](runs/v4_standard) | `completed` | `ab`, `standard` (`budget=2600, group=5`) | `2.1 / 2.0` | `4/9` (`44.4%`) Baseline A & Pipeline B judge-scored | `MDUYSMJmi8A.baseline_a.json`, `MDUYSMJmi8A.verified.json`, `run_metadata.json` |
| [`runs/v5_standard_budget5200`](runs/v5_standard_budget5200) | `completed` | `ab`, `standard` (`budget=5200, group=8`) | `2.1 / 2.0` | `3/9` (`33.3%`) Pipeline B judge-scored | `MDUYSMJmi8A.baseline_a.json`, `MDUYSMJmi8A.verified.json`, `run_metadata.json` |
| [`runs/v6_controlled_incomplete`](runs/v6_controlled_incomplete) | **`incomplete`** | `ab`, `standard` (`budget=2600, group=5`, assertion-aware reviser) | `2.1 / 2.0` | **Judge-scored coverage blocked** (`429` spend limit); **deterministic topic trace: `6/9` kept in A and B** | `MDUYSMJmi8A.baseline_a.json`, `MDUYSMJmi8A.verified.json`, `run_metadata.json` |

> **Provenance note:** All 6 runs above were executed before `tattva-run` exported `*.baseline_a.json`, `*.verified.json`, and `*.run_metadata.json`. Original Markdown, `.eval.json`, `.ab_report.json`, and `.ab_summary.md` files are preserved verbatim without reconstructing `StructuredNote` JSONs. Future `tattva-run` executions automatically write those JSON artifacts.
