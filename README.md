# tattva-agents

**Tattva** turns an English-captioned YouTube video into structured, timestamp-linked notes and
checks them against the source transcript before publishing (see the capstone design doc).

```
1 Transcript gateway → 2 Passage indexer → 3 Notes generator → 4 Evidence retriever
   → 5 Notes evaluator → 6 Quality gate + revision (retry once) → 7 Markdown publisher
```

## Status

| Component | Status |
|---|---|
| 1 Transcript gateway + Playwright caption saver (`src/tattva/gateway`) | ✅ implemented + tested |
| 2 Passage indexer + Chroma store (`src/tattva/indexing`) | ✅ implemented + tested |
| 3 Notes generator + LiteLLM / LangSmith (`src/tattva/llm`, `src/tattva/notes`) | ✅ implemented + tested |
| 4 Evidence retriever (`src/tattva/evaluation/retriever.py`) | ✅ implemented + tested |
| 5 Notes evaluator + Ragas adapter (`src/tattva/evaluation/evaluator.py`) | ✅ implemented + tested |
| 6 Quality gate + LangGraph 1-retry revision (`src/tattva/pipeline`) | ✅ implemented + tested |
| 7 Markdown + Google Drive Docs publisher (`src/tattva/publishing`) | ✅ implemented + tested |
| YouTube MCP server (`src/tattva/mcp`) | ✅ implemented + tested |

## Setup

```bash
python3.12 -m venv .venv            # Python 3.11–3.13 (not 3.15 yet: wheels lag)
.venv/bin/pip install -e ".[dev]"
cp .env.example .env                # optional: proxy / cache settings
```

## Transcript gateway (component 1)

Resolves any YouTube URL form → checks for an **English** caption track (manual preferred over
auto-generated; translations never used) → returns a validated, frozen `Transcript` contract
with stable segment indices and per-segment timestamp deep links. Out-of-scope inputs raise
`UnsupportedInputError` with a stable `ErrorCode` (`invalid_url`, `captions_disabled`,
`no_english_captions`, `video_unavailable`, `age_restricted`, `empty_transcript`); YouTube
problems raise `UpstreamError` (`request_blocked`, `upstream_error`).

```bash
# 1. YouTube URL (cache-first; add --capture to use Playwright on cache miss)
tattva-gateway "https://youtu.be/i1tZN41VKcE?si=OWGYp9Lotz-r_gTp"           # summary
tattva-gateway "https://youtu.be/i1tZN41VKcE?si=OWGYp9Lotz-r_gTp" --capture # Playwright on miss
tattva-capture-captions "https://youtu.be/i1tZN41VKcE?si=OWGYp9Lotz-r_gTp"  # standalone saver
tattva-gateway <url> --check                                                 # pre-flight only
tattva-gateway <url> --format json --out outputs/i1tZN41VKcE.transcript.json
tattva-gateway <url> --format text                                           # [mm:ss] lines

# 2. Saved caption JSON (no browser or YouTube request)
tattva-gateway --from-json path/to/captions.json --url "https://youtu.be/i1tZN41VKcE" \
  --format json --out outputs/i1tZN41VKcE.transcript.json
```

Optional Playwright setup for local visible-browser capture:

```bash
.venv/bin/pip install -e ".[browser]"
.venv/bin/playwright install chromium
```

Exit codes: `0` ok, `2` unsupported input, `3` YouTube/upstream error.

```python
from tattva.gateway import TranscriptGateway, UnsupportedInputError

gw = TranscriptGateway.from_env()
t = gw.fetch("https://youtu.be/i1tZN41VKcE")
t.segments[0].start, t.segment_url(t.segments[0]), t.content_sha256
```

Transcripts are cached locally by default in `data/cache/transcripts/<video_id>.json`
(for both `TranscriptGateway()` and `TranscriptGateway.from_env()`). Repeat calls to
`fetch()`, `check_captions()`, and `get_metadata()`—whether via Python, CLI, or MCP—are
served from the local JSON cache without contacting YouTube again. Pass `refresh=True` /
`--refresh` to re-download. `content_sha256` identifies the frozen version used in an A/B run.

## Passage indexer (component 2)

The indexer normalizes transcript cues (including removing non-speech captions such as
`[Music]`), groups words into overlapping passages, and preserves their source segment range,
timestamps, and YouTube deep links. Passage IDs are deterministic for the same transcript and
chunking settings. Chroma uses its local default embedding function and persists the collection
under `data/chroma`; the embedding model is downloaded on first use if it is not cached.

```bash
tattva-indexer outputs/i1tZN41VKcE.transcript.json
tattva-indexer outputs/i1tZN41VKcE.transcript.json --persist-dir data/chroma --max-words 120 --overlap-words 20
```

```python
from pathlib import Path

from tattva.indexing import ChromaPassageStore, PassageIndexer
from tattva.gateway import Transcript

transcript = Transcript.model_validate_json(
    Path("transcript.json").read_text(encoding="utf-8")
)
with ChromaPassageStore() as store:
    passages = PassageIndexer().index(transcript, store)
    evidence = store.search("What does the speaker say about retrieval?", top_k=5)
```

Re-indexing a video replaces its old passages after the new passages are stored. Search results
include the timestamped source span and its citation URL. To use a non-default embedding function,
pass a Chroma-compatible embedding function to `ChromaPassageStore`.

## Notes generator (component 3 — Baseline A)

Reads indexed passages from Chroma in timestamp order (falling back to `PassageIndexer().build()`),
groups them into ~5-minute / token-budgeted sections, generates concise per-section notes with
strict section-ID validation and code-resolved timestamps + verbatim quotes, checkpoints each
section under `data/cache/note_checkpoints/`, and merges them hierarchically into one validated
`StructuredNote` draft. On timeout or output truncation, the affected section is split and retried
automatically while preserving completed checkpoints.

```bash
# Load .env (OPENAI_API_KEY, TATTVA_LLM_MODEL, LANGSMITH_TRACING, etc.)
set -a && source .env && set +a

# Generate a human-readable Markdown preview or structured JSON draft
.venv/bin/tattva-notes data/cache/transcripts/i1tZN41VKcE.json \
  --format summary --out outputs/i1tZN41VKcE.openai.md

.venv/bin/tattva-notes data/cache/transcripts/OYvlznJ4IZQ.json \
  --model openai/gpt-6.2-sol --format json --out outputs/OYvlznJ4IZQ.draft.json
```

Model runtime is isolated behind `LiteLLMClient` (`TATTVA_LLM_MODEL` / `TATTVA_JUDGE_MODEL`), so
local Ollama (`ollama/qwen3:4b-instruct-2507-q4_K_M`) and OpenAI (`openai/gpt-4o-mini`,
`openai/gpt-6.2-sol`, `openai/gpt-6.2-astra`) are interchangeable with zero code changes. Set
`LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` in `.env` for opt-in LangSmith tracing.
LLM spans include the served model, first-text-token latency, response and stream chunk counts,
duration, finish reason, and token usage when provided by the model API; the `litellm.complete`
span summarizes rather than serializes its prompt and response. Indexing spans report passage
chunk counts/settings and the embedding model, document count, and embedding/upsert duration.
YouTube MCP and Google Drive tool spans record success or failure and duration.

## Evidence retriever, evaluator & LangGraph pipeline (components 4–7)

- **Component 4 (`EvidenceRetriever`):** Resolves cited passage IDs and queries Chroma for top-*k*
  supporting passages scoped to `video_id`.
- **Component 5 (`NotesEvaluator`):** Runs deterministic citation checks (passage existence, video
  duration bounds, span alignment, URL format, verbatim quote match) plus an independent LLM
  grounding judge (and optional Ragas `Faithfulness` via `pip install -e ".[eval]"`).
- **Component 6 (`TattvaPipeline` / LangGraph):** Executes
  `generate → retrieve → evaluate → quality_gate → (revise once → retrieve → evaluate | flag_uncertain) → publish`,
  enforcing a strict 1-retry cap and flagging any remaining uncertain statements.
- **Component 7 (`MarkdownPublisher` & `GoogleDrivePublisher`):** Renders Markdown with clickable
  timestamps, `⚠️ Needs Verification` callouts, and provenance/score footers; optionally uploads and
  updates native Google Docs inside `TATTVA_GDRIVE_FOLDER_ID` using `GOOGLE_OAUTH_TOKEN_JSON` (or a
  service account) and `TATTVA_GDRIVE_DOC_MAP` (`pip install -e ".[gdrive]"`).

```bash
# Score an existing draft (uses 3 concurrent judge workers by default; set --max-workers 1 for sequential)
.venv/bin/tattva-eval outputs/OYvlznJ4IZQ.draft.json --transcript data/cache/transcripts/OYvlznJ4IZQ.json --max-workers 3

# Run Baseline A, Pipeline B, or side-by-side A/B comparison (use separate --out-dir per format/run; interactive --detail prompt if omitted in TTY)
# Exports: <id>.baseline_a.{json,md,eval.json}, <id>.verified.{json,md,eval.json}, <id>.ab_report.json, <id>.ab_summary.md, <id>.run_metadata.json
.venv/bin/tattva-run data/benchmarks/transcripts/i1tZN41VKcE.json --mode ab --detail standard --judge-workers 3 --out-dir outputs/i1tZN41VKcE_standard

# Optional: publish verified note to Google Drive as a versioned Google Doc
.venv/bin/tattva-run data/cache/transcripts/i1tZN41VKcE.json --mode verified --publish-gdrive
```

## Benchmark & Key-idea coverage

- **10-video benchmark:** Frozen transcripts live in [`data/benchmarks/transcripts/`](data/benchmarks/transcripts) and human-annotated golden key ideas live in [`data/benchmarks/annotations/`](data/benchmarks/annotations) (see [`data/benchmarks/README.md`](data/benchmarks/README.md)).
- **Uber pilot (`MDUYSMJmi8A`):** Kept separate from the 10-video benchmark under [`data/pilots/MDUYSMJmi8A/`](data/pilots/MDUYSMJmi8A) (with [`annotation.json`](data/pilots/MDUYSMJmi8A/annotation.json), [`manifest.json`](data/pilots/MDUYSMJmi8A/manifest.json), and archived `runs/`).

```bash
# 1. Re-run the Uber pilot A/B comparison in separate format directories (avoids overwriting)
.venv/bin/tattva-run data/cache/transcripts/MDUYSMJmi8A.json --mode ab --detail standard --judge-workers 3 --out-dir outputs/pilot_uber_standard
.venv/bin/tattva-run data/cache/transcripts/MDUYSMJmi8A.json --mode ab --detail concise  --judge-workers 3 --out-dir outputs/pilot_uber_concise

# 2. Score Key-idea coverage on BOTH A/B arms using the same frozen annotation JSON
.venv/bin/tattva-coverage score outputs/pilot_uber_standard/MDUYSMJmi8A.baseline_a.json \
  --annotation data/pilots/MDUYSMJmi8A/annotation.json --format json \
  --out outputs/pilot_uber_standard/MDUYSMJmi8A.baseline_a.coverage.json

.venv/bin/tattva-coverage score outputs/pilot_uber_standard/MDUYSMJmi8A.verified.json \
  --annotation data/pilots/MDUYSMJmi8A/annotation.json --format json \
  --out outputs/pilot_uber_standard/MDUYSMJmi8A.verified.coverage.json

# 3. Run the 10-video benchmark across the bundled transcripts (writes per-video A/B + StructuredNote JSONs)
for tf in data/benchmarks/transcripts/*.json; do
  .venv/bin/tattva-run "$tf" --mode ab --detail standard --judge-workers 3 --out-dir outputs/benchmark_standard
done

# Generate blank human-annotation templates if adding new transcripts
.venv/bin/tattva-coverage init --transcripts-dir data/benchmarks/transcripts --out-dir data/benchmarks/annotations
```

## Comparative evaluation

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

## YouTube MCP server

Tools: `check_english_captions`, `get_video_metadata`, `get_transcript` (paged, text or
segments), `get_transcript_window` (verify a timestamp citation), `search_transcript` (lexical).

```bash
tattva-youtube-mcp        # stdio transport
```

MCP client config (Antigravity / Claude Desktop / Cursor style):

```json
{
  "mcpServers": {
    "tattva-youtube": {
      "command": "/ABS/PATH/tattva-agents/.venv/bin/tattva-youtube-mcp",
      "env": { "TATTVA_CACHE_DIR": "/ABS/PATH/tattva-agents/data/cache/transcripts" }
    }
  }
}
```

> The LangGraph pipeline calls `TranscriptGateway` directly rather than through MCP, matching
> the design's "bounded correction, no unrestricted agent tool use". MCP is for interactive
> use, debugging, and benchmark annotation.

## Tests

```bash
.venv/bin/pytest            # offline unit tests (fake backend)
.venv/bin/pytest -m live    # hits real YouTube with the example video
.venv/bin/ruff check src tests
```

## Failure log / design pivots

- **`mcp` 2.x API change:** `FastMCP` was renamed to `MCPServer`; server targets `mcp>=2.3`.
- **Auto-generated caption tags:** Captions contain inline tags like `[music]`; the gateway keeps
  them verbatim (lossless) and the Passage indexer strips non-speech cues during normalization.
- **Cloud IP blocking & local caption saver:** YouTube blocks most cloud/datacenter IPs, and the
  official YouTube Data API only downloads captions for videos you own. We added a cache-first
  local Playwright caption saver (`--capture` / `tattva-capture-captions`) plus a `--from-json`
  input path so hosted apps and A/B benchmarks can run deterministically without contacting YouTube.
- **YouTube transcript panel DOM changes:** YouTube migrated its watch-page transcript panel from
  `ytd-transcript-segment-renderer` to `transcript-segment-view-model`, and on multilingual videos
  defaults to the primary audio language with no panel switcher. `caption_saver.py` now checks
  `ytInitialPlayerResponse.captions` up front (enforcing English-only and preferring manual tracks),
  scrolls the transcript panel for lazy-loaded long videos, and falls back cleanly if the panel
  displays non-Latin script on a multilingual video that has an English track.
- **Long-video Ollama timeouts → sectioned map-reduce + checkpoints:** Single-shot generation on
  40-minute transcripts (~66 passages) exceeded the 300 s timeout on local `qwen3:4b-instruct`
  (and LiteLLM's `ollama/` prefix used `/api/generate` instead of `/api/chat`). We switched Ollama
  calls to `ollama_chat/`, added ~5-minute token-budgeted sectioning with split-and-retry recovery,
  fingerprint-keyed section checkpoints (cutting a 40-min rerun from `364 s` to `108 s` with 10/10
  sections reused), and bounded hierarchical merging.
- **Model pivot (local 4B Qwen → OpenAI `gpt-4o-mini` / `gpt-6.2-sol` + `gpt-6.2-astra`):**
  Qualitative review of Baseline A `.md` outputs showed local `qwen3:4b-instruct` took ~6 min cold
  on 40-minute videos and duplicated 4 of 6 Key Ideas verbatim into Attributed Claims on
  `OYvlznJ4IZQ` (`35.7%` groundedness, `23.7%` attribution), whereas `openai/gpt-4o-mini` finished
  a 37-minute video (`i1tZN41VKcE`) in ~1 min with zero duplication and consistent speaker-hedging
  tags. To eliminate judge self-bias and target ≥95% groundedness, `.env.example` pairs
  `openai/gpt-6.2-sol` (creator) with `openai/gpt-6.2-astra` (independent judge); full 10-video
  benchmark results on that pairing will be recorded once all 10 videos are rerun.
- **Reasoning-model `temperature` compatibility:** Reasoning models (`gpt-6.2-sol`, `gpt-6.2-astra`)
  reject `temperature=0.0` unless `litellm.drop_params = True` is enabled; added `drop_params=True`
  plus configurable `TATTVA_REASONING_EFFORT` / `TATTVA_JUDGE_REASONING_EFFORT` (`low`).
- **Judge-jitter regressions on untouched items → scoped post-revision re-evaluation:** In our
  10-video `gpt-4o-mini` A/B run (mean groundedness `86.6% → 94.0%`, `100.0%` attribution, `0.0%`
  unsupported claims, `11` fixed), `mIlw5j3WyVk` regressed `92.3% → 84.6%` (`idea-6`) even though
  `NoteReviser` had not edited `idea-6` — re-judging all items post-revision introduced LLM variance
  on untouched items. We updated `NotesEvaluator.evaluate()` and `graph.py` to carry forward
  existing `ItemEvaluation` results for untouched items and only re-judge `revised_item_ids`.
