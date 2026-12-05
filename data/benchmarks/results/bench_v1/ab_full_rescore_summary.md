# Benchmark v1: Baseline A vs Pipeline B (full re-score)

Baseline A as judged in the run; Pipeline B re-judged in full by `tattva-rejudge` (flags stripped).
Generator `anthropic/claude-sonnet-5-5` (effort high), judge `anthropic/claude-opus-5-5` (effort medium), `top_k=5`, chunking 120/20.
Coverage: golden key ideas captured (`tattva-coverage score-dir`, same judge).

| Video | Min | Groundedness A → B | Citations A → B | Unsupported assertions A → B | Gate A / B | Coverage A → B |
|---|---:|---:|---:|---:|---:|---:|
| `31GUkCBD-Uc` | 22 | 85.0% → 95.0% | 79.4% → 100.0% | 1.3% → 0.0% | fail / fail | 10/10 → 10/10 |
| `OYvlznJ4IZQ` | 44 | 66.7% → 91.7% | 45.5% → 82.6% | 0.0% → 0.0% | fail / fail | 8/10 → 7/10 |
| `aircAruvnKk` | 18 | 93.3% → 100.0% | 68.0% → 92.3% | 0.0% → 0.0% | fail / fail | 10/10 → 10/10 |
| `eMlx5fFNoYc` | 26 | 100.0% → 100.0% | 94.9% → 100.0% | 0.0% → 0.0% | fail / pass | 10/10 → 10/10 |
| `hX140a5klW0` | 28 | 85.7% → 95.2% | 80.7% → 87.1% | 2.5% → 0.0% | fail / fail | 10/10 → 10/10 |
| `i1tZN41VKcE` | 38 | 54.5% → 72.7% | 40.0% → 81.0% | 3.8% → 1.9% | fail / fail | 8/10 → 7/10 |
| `iVCDIOf7vXw` | 29 | 81.0% → 95.2% | 89.2% → 94.6% | 0.0% → 0.0% | fail / fail | 9/10 → 9/10 |
| `kCc8FmEb1nY` | 116 | 52.0% → 84.0% | 4.2% → 44.9% | 6.7% → 1.9% | fail / fail | 9/10 → 8/10 |
| `mIlw5j3WyVk` | 11 | 100.0% → 100.0% | 100.0% → 100.0% | 0.0% → 0.0% | pass / pass | 10/10 → 10/10 |
| `wjZofJX0v4M` | 27 | 90.5% → 100.0% | 91.4% → 94.4% | 1.4% → 0.0% | fail / fail | 6/10 → 6/10 |
| **mean, all 10** | | 80.9% → 93.4% | 69.3% → 87.7% | 1.6% → 0.4% | 1 / 2 passed | 90/100 → 87/100 |
| **mean, 9 videos ≤45 min** | | 84.1% → 94.4% | 76.6% → 92.4% | 1.0% → 0.2% | 1 / 2 passed | 81/90 → 79/90 |

Pipeline B carry-forward groundedness (overstates B): 96.1% (all 10). Regressed items: 0; flagged items in B: 24.
