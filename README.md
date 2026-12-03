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
# Score an existing draft
.venv/bin/tattva-eval outputs/OYvlznJ4IZQ.draft.json --transcript data/cache/transcripts/OYvlznJ4IZQ.json

# Run Baseline A, Pipeline B, or side-by-side A/B comparison
.venv/bin/tattva-run data/cache/transcripts/i1tZN41VKcE.json --mode ab --out-dir outputs

# Optional: publish verified note to Google Drive as a versioned Google Doc
.venv/bin/tattva-run data/cache/transcripts/i1tZN41VKcE.json --mode verified --publish-gdrive
```

## Benchmark & Key-idea coverage

```bash
# Run the 10-video Baseline A vs. Pipeline B benchmark on cached transcripts
.venv/bin/tattva-benchmark data/cache/transcripts --out-dir outputs/benchmark

# Generate human-annotation templates under data/benchmarks/annotations/
.venv/bin/tattva-coverage init --transcripts-dir data/cache/transcripts

# Score Key-idea coverage (target >= 85%) against filled human annotations
.venv/bin/tattva-coverage score --notes-dir outputs/benchmark --annotations-dir data/benchmarks/annotations
```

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
