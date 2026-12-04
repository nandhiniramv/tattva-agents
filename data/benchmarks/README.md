# Tattva Benchmark & Golden Annotations

This directory holds the frozen benchmark assets used to evaluate Tattva reproducibly:

- `transcripts/` — the 10 frozen English YouTube transcripts (`Transcript` JSONs).
- `annotations/` — human-annotated golden key ideas (`VideoAnnotation` JSONs), one per video.

## How to Annotate (`annotations/<video_id>.json`)

See [`annotations/LPZh9BOjkQs.json`](annotations/LPZh9BOjkQs.json) for a filled example.

1. Open your assigned `<video_id>.json` and watch its `canonical_url` video.
2. Fill **`key_ideas`** (~7–10 core concepts per video):
   - `"idea"`: 1 concise sentence describing the concept in your own words.
   - `"start_seconds"` / `"end_seconds"`: **total seconds** (e.g., `6m 28s` = `388`, not `6.28`).
   - `"timestamp_url"`: YouTube link at that timestamp (e.g., `https://youtu.be/...&t=388`).
   - Delete any unused `"gold-idea-..."` placeholder entries, or add more if needed.
3. Leave **`claims`** empty — `tattva-coverage score` only evaluates `key_ideas`.
4. Commit and push your updated `data/benchmarks/annotations/<video_id>.json` file(s).

## Running Benchmark & Coverage Scoring

```bash
set -a && source .env && set +a

# Run Baseline A vs. Pipeline B on the frozen benchmark transcripts
.venv/bin/tattva-benchmark data/benchmarks/transcripts --out-dir outputs/benchmark

# Score Key-idea coverage (target >= 85%) against filled annotations
.venv/bin/tattva-coverage score \
  --notes-dir outputs/benchmark \
  --annotations-dir data/benchmarks/annotations
```
