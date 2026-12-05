# Tattva benchmark: Baseline A vs. Pipeline B

- Generator: `anthropic/claude-sonnet-5-5` (effort `high`) · Judge: `anthropic/claude-opus-5-5` (effort `medium`) · Detail: `standard` · Run: `ce0148231fc1`
- Videos: 3 · Completed A/B: 3 · Operational reliability: 100.0%

| Video | Groundedness (A → B) | Attribution (A → B) | Unsupported assertions (A → B) | Not fully supported (A → B) | Fixed | Regressed | Flagged | Gate (B) |
|---|---|---|---|---|---:|---:|---:|---|
| `iVCDIOf7vXw` | 81.0% → 100.0% (+19.1%) | 89.2% → 94.6% (+5.4%) | 0.0% → 0.0% | 5.4% → 0.0% | 4 | 0 | 1 | FLAGGED |
| `kCc8FmEb1nY` | 52.0% → 84.0% (+32.0%) | 4.2% → 44.9% (+40.7%) | 6.7% → 1.0% | 14.4% → 3.9% | 10 | 0 | 14 | FLAGGED |
| `wjZofJX0v4M` | 90.5% → 100.0% (+9.5%) | 91.4% → 94.4% (+3.0%) | 1.4% → 0.0% | 2.9% → 0.0% | 2 | 0 | 1 | FLAGGED |

## Cross-video means (completed videos)

| Metric | Baseline A | Pipeline B |
|---|---:|---:|
| Groundedness | 74.5% | 94.7% |
| Citation accuracy | 61.6% | 78.0% |
| Unsupported assertions | 2.7% | 0.3% |
| Not fully supported assertions | 7.6% | 1.3% |
| Quality gate pass | 0/3 | 0/3 |

Fixed items: 16 · Regressed: 0 · Flagged: 16
