# Benchmark v2: Baseline A vs Pipeline B (full re-score)

Baseline A as judged in the run; Pipeline B re-judged in full by `tattva-rejudge` (flags stripped).
Generator `anthropic/claude-sonnet-5-5` (effort high, prompt 2.3), judge `anthropic/claude-opus-5-5` (effort medium, judge prompt 2.1), `top_k=5`, chunking 120/20.
Pipeline B: one revision with citation repair, minimal-edit rewrites and the no-regression guard.
Gate: strict (three targets and every item passing), recounted with `gate_status()`; the run itself stored a gate allowing one flagged item.
Coverage: golden key ideas captured (`tattva-coverage score-dir`, same judge).

| Video | Min | Groundedness A → B | Citations A → B | Unsupported assertions A → B | Gate A / B | Coverage A → B |
|---|---:|---:|---:|---:|---:|---:|
| `31GUkCBD-Uc` | 22 | 100.0% → 100.0% | 100.0% → 100.0% | 0.0% → 0.0% | pass / pass | 10/10 → 10/10 |
| `OYvlznJ4IZQ` | 44 | 71.4% → 92.9% | 35.0% → 80.0% | 2.0% → 0.0% | fail / fail | 8/10 → 8/10 |
| `aircAruvnKk` | 18 | 100.0% → 100.0% | 90.6% → 100.0% | 0.0% → 0.0% | fail / pass | 10/10 → 10/10 |
| `eMlx5fFNoYc` | 26 | 95.2% → 100.0% | 100.0% → 100.0% | 0.0% → 0.0% | fail / pass | 10/10 → 10/10 |
| `hX140a5klW0` | 28 | 85.7% → 95.2% | 86.7% → 93.8% | 0.0% → 0.0% | fail / fail | 10/10 → 10/10 |
| `i1tZN41VKcE` | 38 | 58.3% → 100.0% | 45.5% → 92.0% | 3.9% → 0.0% | fail / fail | 6/10 → 7/10 |
| `iVCDIOf7vXw` | 29 | 90.5% → 100.0% | 84.2% → 100.0% | 1.1% → 0.0% | fail / pass | 8/10 → 9/10 |
| `kCc8FmEb1nY` | 116 | 41.7% → 100.0% | 14.6% → 75.8% | 7.6% → 0.0% | fail / fail | 8/10 → 8/10 |
| `mIlw5j3WyVk` | 11 | 100.0% → 100.0% | 100.0% → 100.0% | 0.0% → 0.0% | pass / pass | 10/10 → 10/10 |
| `wjZofJX0v4M` | 27 | 95.2% → 100.0% | 81.8% → 100.0% | 1.4% → 0.0% | fail / pass | 9/10 → 8/10 |
| **mean, all 10** | | 83.8% → 98.8% | 73.8% → 94.2% | 1.6% → 0.0% | 2 / 6 passed | 89/100 → 90/100 |
| **mean, 9 videos ≤45 min** | | 88.5% → 98.7% | 80.4% → 96.2% | 0.9% → 0.0% | 2 / 6 passed | 81/90 → 82/90 |

Pipeline B carry-forward groundedness (overstates B): 99.5% (all 10). Regressed items: 0; flagged items in B: 6.
