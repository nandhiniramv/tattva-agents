# Archived runs (pre-Claude)

These runs used earlier model pairs and are kept only as evidence for the design pivots
recorded in the main [README](../../README.md#design-pivots). They are **not** current results.
Tattva moved from local Qwen → `openai/gpt-4o-mini` → `openai/gpt-6.2-sol` + `gpt-6.2-astra`,
and then to `anthropic/claude-sonnet-5-5` + `anthropic/claude-opus-5-5` after the OpenAI
project hit its spend limit (`429`) during the `v6` Uber run.

All of these runs also predate per-run LangGraph thread IDs and Chroma version checks.

| Folder | Models (generator / judge) | What it backs |
|---|---|---|
| [`qwen3-4b_baseline/`](qwen3-4b_baseline) | `ollama/qwen3:4b-instruct` / `openai/gpt-6.2-sol` | `OYvlznJ4IZQ` Baseline A: 35.7% groundedness, 23.7% citation accuracy |
| [`gpt-4o-mini_benchmark/`](gpt-4o-mini_benchmark) | `openai/gpt-4o-mini` / same model (self-judged) | 10-video A/B: mean groundedness 86.6% → 94.0%; `mIlw5j3WyVk` judge-jitter regression |
| [`openai_sol_astra_uber_pilot/`](openai_sol_astra_uber_pilot) | `openai/gpt-6.2-sol` / `openai/gpt-6.2-astra` | Uber pilot `v2`–`v6` (details below) |

## Uber pilot on gpt-6.2-sol / gpt-6.2-astra (archived write-up)

> Key-idea coverage figures below (6/9, 5/9, 4/9, 3/9) came from judge runs whose
> `.coverage.json` reports were **not archived**; treat them as unverified.


We evaluated whether one targeted, evidence-grounded revision improves the factual support and citation accuracy of YouTube notes. This worked example uses [Uber’s AI infra, from the inside](https://www.youtube.com/watch?v=MDUYSMJmi8A) (`MDUYSMJmi8A`). We ran the comparison in both `standard` and `concise` formats.

### Method

For each format, both arms started from the same generated draft.

- **Arm A (`baseline_a`)** generated a one-shot draft, retrieved transcript evidence, and scored the draft without revising it.
- **Arm B (`pipeline_b`)** reused Arm A’s draft. The LangGraph pipeline retrieved evidence, evaluated the draft, and applied one targeted revision to items that failed the quality gate. It then retrieved evidence for the revised items, re-evaluated them, and carried forward the scores for unchanged items.

Both arms used `openai/gpt-6.2-sol` with generator prompt `2.1` and `openai/gpt-6.2-astra` with assertion-level judge prompt `2.0`. The judge used three workers and evaluated factual assertions in the summary, key ideas, and attributed claims.

### Results

| Format | Arm | Items scored / expected | Groundedness | Partial / unsupported / contradicted items | Citation accuracy | Unsupported claims | Quality gate |
|---|---|---:|---:|---:|---:|---:|---|
| Standard | A | 19/19 | 14/19 (73.7%) | 5 / 0 / 0 | 16/32 (50.0%) | 0/7 (0.0%) | Fail |
| Standard | B | 19/19 | 19/19 (100.0%) | 0 / 0 / 0 | 34/34 (100.0%) | 0/7 (0.0%) | Pass |
| Concise | A | 14/14 | 9/14 (64.3%) | 5 / 0 / 0 | 12/26 (46.2%) | 0/6 (0.0%) | Fail |
| Concise | B | 14/14 | 14/14 (100.0%) | 0 / 0 / 0 | 26/26 (100.0%) | 0/6 (0.0%) | Pass |

All four evaluations completed with zero failed items and zero retries. Arm B totals include scores carried forward for unchanged items. The standard revision changed the number of citations from 32 to 34, so citation accuracy uses each output’s own denominator.

The standard revision fixed **10 items** and the concise revision fixed **8 items**, with zero regressions or flags recorded by the evaluator. These fixes included wording and citation repairs. Both baselines already recorded zero unsupported claims on the reported metric. The grounding gains came from resolving partial support.

### Key-idea coverage

We also scored the notes against nine reference ideas for this episode. This measures how much of the episode the notes capture, alongside whether the included material is supported.

| Output | Reference ideas covered | Missed fixture IDs |
|---|---:|---|
| Old `v2.0` (`langsmith_test`, pre-detail) | 6/9 (66.7%) | `tiers-3`, `minion-5`, `testing-7` |
| New `v2.1` `v4` concise, Pipeline B | 5/9 (55.6%) | `aiguard-2`, `tiers-3`, `harness-4`, `delivery-8` |
| New `v2.1` `v4` standard, Baseline A | 4/9 (44.4%) | `aiguard-2`, `tiers-3`, `harness-4`, `minion-5`, `testing-7` |
| New `v2.1` `v4` standard, Pipeline B | 4/9 (44.4%) | `aiguard-2`, `tiers-3`, `harness-4`, `minion-5`, `testing-7` |
| Later `v2.1` `v5` standard (`budget=5200`), Pipeline B | 3/9 (33.3%) | `aiguard-2`, `tiers-3`, `harness-4`, `minion-5`, `testing-7`, `delivery-8` |

Standard `v4` coverage stayed at **4/9** after revision. Concise `v4` Pipeline B covered **5/9** (`v4` Concise Baseline A coverage was not measured). In the later `v5` run (which raised `synthesis_input_tokens` to `5200` and skipped intermediate group-merges, emitting `11` items total despite `100.0%` groundedness and `100.0%` citation accuracy on `17/17` citations), coverage dropped further to **3/9**.

In a controlled follow-up (`v6_controlled`, restoring `synthesis_input_tokens=2600` and `max_items_per_section=5` with the assertion-aware reviser), Baseline A completed `15/15` (`8/15` / `53.3%` groundedness, `12/27` / `44.4%` citation accuracy) and Pipeline B scored `12/15` (`12/12` of scored items grounded, `21/27` / `77.8%` citation accuracy) before hitting the OpenAI project's enforced spend limit (`429`) on `claim-3`–`claim-5`, which `NotesEvaluator` marked `evaluation_incomplete=True` (`gate=False`). Live `KeyIdeaCoverageEvaluator` scoring on `v6_controlled` was therefore blocked; deterministic tracing across the cached `v2.1` section notes (`sec-00`–`sec-20`), `Baseline A`, and `Pipeline B` showed **6/9** reference topics (`harness-4`, `minion-5`, `review-6`, `testing-7`, `delivery-8`, `support-9`) kept in both A and B, `plat-1` dropped during revision, `aiguard-2` dropped during hierarchical merge, and `tiers-3` missed during section extraction.

### Failure analysis and fixes

| Failure observed in the baseline | What the revision changed |
|---|---|
| **Testing workflows blurred together.** The draft grouped branch staging and regression checks in a single claim. | The revision distinguished Slate’s routing of test requests to Slate environments from Match Guard’s pre-deployment checks based on combinations derived from live traffic. [Slate, 1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s) · [Match Guard, 1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s) |
| **An approximate service count read as exact.** The draft said Uber grew from two services to thousands. | The revision changed this to “about two services to thousands of services,” preserving the speaker’s approximation. [Service growth, 06:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=360s) |
| **A timing estimate and a human-review qualifier were bundled together.** The draft attached “with human review retained” to the weeks-to-days estimate. | The revision narrowed the claim to the speaker’s estimate for turning a customer-support runbook into an AI-agent policy. [Support policy workflow, 1:28:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5318s) |
| **Supported claim lacked the Jaeger passage citation (`v5` `idea-4`).** The draft described Slate’s Jaeger trace-baggage routing but cited a passage omitting Jaeger. | The assertion-aware reviser repaired the citation to the supporting Jaeger passage (`MDUYSMJmi8A-630b8ffd...`) while preserving the routing and replay wording. |

### Runtime and saved evidence

With three judge workers, the standard run took approximately **4m 16s** and the concise run took **3m 54s**. Both reused cached section notes and started with fresh LangGraph thread checkpoints. These timings include final synthesis, baseline evaluation, one targeted revision, and scoped re-evaluation. On a matched 4-item saved batch, 3 judge workers cut evaluation time from `46.17s` (1 worker) to `19.17s` (2.41× faster) with identical `4/4` scoring; full A/B wall-clock speedup was not measured sequentially.

Each format produced `MDUYSMJmi8A.ab_report.json`, `MDUYSMJmi8A.baseline_a.md`, and `MDUYSMJmi8A.verified.md`.

### Decision and limitations

For this **single-video (`MDUYSMJmi8A`)** evaluation:
- **Arm selection**: We chose **Pipeline B** over one-shot Baseline A because it raised judged source support and citation accuracy to `100.0%` in both `v4` `standard` (`19/19`, `34/34`) and `v4` `concise` (`14/14`, `26/26`), and `100.0%` on `v5` (`11/11`, `17/17`).
- **Configuration decision**: We kept the restored `synthesis_input_tokens=2600`, `max_items_per_section=5` merge configuration alongside the assertion-aware reviser (`v6_controlled`), rather than `v5` (`budget=5200`), because `v5` skipped intermediate group-merges and dropped coverage to `3/9`, whereas `v6_controlled` retained `6/9` reference topics in both `Baseline A` and `Pipeline B`.
- **Limitations & pending checks**: Findings above are from one 94-minute episode with scoped re-evaluation after revision. Live `KeyIdeaCoverageEvaluator` scoring on `v6_controlled` and the remaining 3 `Pipeline B` judge items (`claim-3`–`claim-5`) are pending an OpenAI project spend-limit increase, as is the full 10-video annotated benchmark rerun.

