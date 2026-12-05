# Tattva benchmark & golden annotations

- `transcripts/`: the 10 frozen English YouTube transcripts (`Transcript` JSON).
- `annotations/`: human golden key ideas (`VideoAnnotation` JSON), one per video.

## How to annotate (`annotations/<video_id>.json`)

Annotate **before** reading any model output, so the gold set isn't biased by it.
See [`annotations/LPZh9BOjkQs.json`](annotations/LPZh9BOjkQs.json) for a filled example.

1. Open your `<video_id>.json` and watch its `canonical_url`.
2. Set `annotators` to the people who actually annotated this file.
3. Fill **`key_ideas`** (~7–10 core concepts):
   - `idea`: one sentence in your own words.
   - `start_seconds` / `end_seconds`: **total seconds** (`6m 28s` = `388`).
   - `timestamp_url`: YouTube link at that time (`https://youtu.be/<id>?t=388`).
   - Delete unused `gold-idea-…` placeholders, or add more.
4. Leave `claims` empty. Coverage scoring only uses `key_ideas`.
5. Commit the updated file.

## Run the benchmark

```bash
set -a && source .env && set +a
# Effort comes from .env (TATTVA_REASONING_EFFORT=high, TATTVA_JUDGE_REASONING_EFFORT=medium)
# and is kept when --model/--judge-model are passed. Check the first log line shows both.

# A/B on all 10 videos. State (Chroma, LangGraph SQLite, section checkpoints) is fresh per --out-dir.
.venv/bin/tattva-benchmark data/benchmarks/transcripts --out-dir outputs/bench_v1 \
  --detail standard --judge-workers 3 \
  --model anthropic/claude-sonnet-5-5 --judge-model anthropic/claude-opus-5-5

# Resume after an interruption (skips videos that already have <id>.ab_report.json)
.venv/bin/tattva-benchmark data/benchmarks/transcripts --out-dir outputs/bench_v1 --skip-existing \
  --model anthropic/claude-sonnet-5-5 --judge-model anthropic/claude-opus-5-5

# Retrieval recall@k against the gold spans (local embeddings, no LLM calls)
.venv/bin/tattva-retrieval-eval --out-dir outputs/retrieval_eval

# Key-idea coverage for both arms (skips videos whose annotation is still blank)
.venv/bin/tattva-coverage score-dir --notes-dir outputs/bench_v1 \
  --annotations-dir data/benchmarks/annotations --judge-model anthropic/claude-opus-5-5
```

Outputs: per-video A/B files plus `benchmark_summary.{md,json}` (combined table, cross-video
means, operational reliability, failures) and `coverage_summary.md`.
