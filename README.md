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
| 1 Transcript gateway (`src/tattva/gateway`) | ✅ implemented + tested |
| 2 Passage indexer (`src/tattva/indexing`) | ✅ implemented + tested |
| YouTube MCP server (`src/tattva/mcp`) | ✅ implemented + tested |
| 3–7 | ⏳ not started |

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

- `mcp` 2.x renamed `FastMCP` → `MCPServer`; server targets `mcp>=2.3`.
- Auto-generated captions contain inline tags like `[music]`; the gateway keeps them verbatim
  (lossless) — stripping belongs in the Passage indexer's normalisation.
- YouTube blocks most cloud/datacenter IPs: configure a proxy in `.env` for CI/servers.
