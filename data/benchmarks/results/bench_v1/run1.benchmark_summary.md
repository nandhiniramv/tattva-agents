# Tattva benchmark: Baseline A vs. Pipeline B

- Generator: `anthropic/claude-sonnet-5-5` (effort `high`) · Judge: `anthropic/claude-opus-5-5` (effort `medium`) · Detail: `standard` · Run: `f8661982bd71`
- Videos: 9 · Completed A/B: 6 · Operational reliability: 66.7%

| Video | Groundedness (A → B) | Attribution (A → B) | Unsupported assertions (A → B) | Not fully supported (A → B) | Fixed | Regressed | Flagged | Gate (B) |
|---|---|---|---|---|---:|---:|---:|---|
| `31GUkCBD-Uc` | 85.0% → 100.0% (+15.0%) | 79.4% → 100.0% (+20.6%) | 1.3% → 0.0% | 4.0% → 0.0% | 5 | 0 | 0 | PASS |
| `OYvlznJ4IZQ` | 66.7% → 100.0% (+33.3%) | 45.5% → 82.6% (+37.2%) | 0.0% → 0.0% | 11.9% → 0.0% | 5 | 0 | 2 | FLAGGED |
| `aircAruvnKk` | 93.3% → 100.0% (+6.7%) | 68.0% → 92.3% (+24.3%) | 0.0% → 0.0% | 1.9% → 0.0% | 3 | 0 | 1 | FLAGGED |
| `eMlx5fFNoYc` | 100.0% → 100.0% (+0.0%) | 94.9% → 100.0% (+5.1%) | 0.0% → 0.0% | 0.0% → 0.0% | 2 | 0 | 0 | PASS |
| `hX140a5klW0` | 85.7% → 95.2% (+9.5%) | 80.7% → 93.5% (+12.9%) | 2.5% → 0.0% | 4.9% → 1.2% | 2 | 0 | 2 | FLAGGED |
| `i1tZN41VKcE` | 54.5% → 81.8% (+27.3%) | 40.0% → 71.4% (+31.4%) | 3.8% → 1.8% | 22.6% → 3.6% | 4 | 0 | 3 | FLAGGED |

## Cross-video means (completed videos)

| Metric | Baseline A | Pipeline B |
|---|---:|---:|
| Groundedness | 80.9% | 96.2% |
| Citation accuracy | 68.1% | 90.0% |
| Unsupported assertions | 1.3% | 0.3% |
| Not fully supported assertions | 7.6% | 0.8% |
| Quality gate pass | 0/6 | 2/6 |

Fixed items: 21 · Regressed: 0 · Flagged: 8

## Failures

| Video | Status | Stage | Error |
|---|---|---|---|
| `iVCDIOf7vXw` | baseline_only | pipeline_b | LLMError: LLM call to 'anthropic/claude-sonnet-5-5' failed: litellm.BadRequestError: AnthropicException - b'{"type":"error","error":{"type":"invalid_request_error","message":"Your credit balance is to |
| `kCc8FmEb1nY` | failed | baseline_a | SectionGenerationError: Section sec-00 (00:00-04:49) failed: LLM call to 'anthropic/claude-sonnet-5-5' failed: litellm.BadRequestError: AnthropicException - b'{"type":"error","error":{"type":"invalid_ |
| `wjZofJX0v4M` | failed | baseline_a | SectionGenerationError: Section sec-00 (00:00-04:42) failed: LLM call to 'anthropic/claude-sonnet-5-5' failed: litellm.BadRequestError: AnthropicException - b'{"type":"error","error":{"type":"invalid_ |
