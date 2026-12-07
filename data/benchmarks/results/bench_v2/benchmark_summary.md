# Tattva benchmark: Baseline A vs. Pipeline B

- Generator: `anthropic/claude-sonnet-5-5` (effort `high`) · Judge: `anthropic/claude-opus-5-5` (effort `medium`) · Detail: `standard` · Run: `cadcf57d0b70`
- Videos: 10 · Completed A/B: 10 · Operational reliability: 100.0%

| Video | Groundedness (A → B) | Attribution (A → B) | Citations per assertion (A → B) | Unsupported assertions (A → B) | Not fully supported (A → B) | Fixed | Regressed | Flagged | Gate (B) | Strict gate (B) |
|---|---|---|---|---|---|---:|---:|---:|---|---|
| `31GUkCBD-Uc` | 100.0% → 100.0% (+0.0%) | 100.0% → 100.0% (+0.0%) | 100.0% → 100.0% | 0.0% → 0.0% | 0.0% → 0.0% | 0 | 0 | 0 | PASS | PASS |
| `OYvlznJ4IZQ` | 71.4% → 100.0% (+28.6%) | 35.0% → 100.0% (+65.0%) | 60.9% → 100.0% | 2.0% → 0.0% | 9.8% → 0.0% | 10 | 0 | 0 | PASS | PASS |
| `aircAruvnKk` | 100.0% → 100.0% (+0.0%) | 90.6% → 100.0% (+9.4%) | 98.1% → 100.0% | 0.0% → 0.0% | 0.0% → 0.0% | 1 | 0 | 0 | PASS | PASS |
| `eMlx5fFNoYc` | 95.2% → 100.0% (+4.8%) | 100.0% → 100.0% (+0.0%) | 100.0% → 100.0% | 0.0% → 0.0% | 1.4% → 0.0% | 1 | 0 | 0 | PASS | PASS |
| `hX140a5klW0` | 85.7% → 95.2% (+9.5%) | 86.7% → 100.0% (+13.3%) | 95.7% → 100.0% | 0.0% → 0.0% | 5.2% → 1.3% | 3 | 0 | 1 | PASS | FAIL |
| `i1tZN41VKcE` | 58.3% → 100.0% (+41.7%) | 45.5% → 100.0% (+54.5%) | 69.2% → 100.0% | 3.9% → 0.0% | 17.6% → 0.0% | 7 | 0 | 0 | PASS | PASS |
| `iVCDIOf7vXw` | 90.5% → 100.0% (+9.5%) | 84.2% → 100.0% (+15.8%) | 93.6% → 100.0% | 1.1% → 0.0% | 3.5% → 0.0% | 4 | 0 | 0 | PASS | PASS |
| `kCc8FmEb1nY` | 41.7% → 100.0% (+58.3%) | 14.6% → 75.8% (+61.1%) | 54.3% → 93.1% | 7.6% → 0.0% | 20.9% → 0.0% | 15 | 0 | 5 | FLAGGED | FAIL |
| `mIlw5j3WyVk` | 100.0% → 100.0% (+0.0%) | 100.0% → 100.0% (+0.0%) | 100.0% → 100.0% | 0.0% → 0.0% | 0.0% → 0.0% | 0 | 0 | 0 | PASS | PASS |
| `wjZofJX0v4M` | 95.2% → 100.0% (+4.8%) | 81.8% → 100.0% (+18.2%) | 92.2% → 100.0% | 1.4% → 0.0% | 1.4% → 0.0% | 3 | 0 | 0 | PASS | PASS |

## Cross-video means (completed videos)

| Metric | Baseline A | Pipeline B |
|---|---:|---:|
| Groundedness | 83.8% | 99.5% |
| Citation accuracy | 73.8% | 97.6% |
| Citations per assertion | 86.4% | 99.3% |
| Unsupported assertions | 1.6% | 0.0% |
| Not fully supported assertions | 6.0% | 0.1% |
| Quality gate pass (≤1 item flagged) | 3/10 | 9/10 |
| Strict gate pass (every item) | 2/10 | 8/10 |

Fixed items: 44 · Regressed: 0 · Flagged: 6
