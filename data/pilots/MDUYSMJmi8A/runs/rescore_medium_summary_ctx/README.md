# Uber full re-score with current settings (2026-12-05)

Both arms of [`../claude_standard`](../claude_standard) re-judged in full with `tattva-rejudge`
(no regeneration): judge `anthropic/claude-opus-5-5` at effort `medium`, retrieval `top_k=3`
(as the original run), summary evidence = 15 retrieved passages + up to 25 key-idea citations,
thinking headroom on. *Original* in the summary table is the saved judge-`low` evaluation
(carry-forward for Pipeline B).

```bash
.venv/bin/tattva-rejudge <copy of claude_standard> --arms verified baseline_a \
  --transcripts-dir data/pilots/MDUYSMJmi8A
```

## Update: Pipeline B re-judged without pipeline flags (2026-12-05)

The first B re-score judged B's saved, already-flagged note, so the evaluator capped the 9
flagged items at "partially supported" and the summary was judged with its flag note attached.
`MDUYSMJmi8A.verified.full_rescore.eval.json` is now the re-score with flags stripped
(`tattva-rejudge` after commit `40fb168`); the earlier file is kept as
`MDUYSMJmi8A.verified.full_rescore.flagged.eval.json`. Baseline A had no flags and is unchanged.

| Pipeline B | Flagged note (old) | Flags stripped (current) |
|---|---:|---:|
| Groundedness | 12/21 (57.1%) | 15/21 (71.4%) |
| Citation accuracy | 22/38 (57.9%) | 22/38 (57.9%) |
| Unsupported assertions | 2/84 (2.4%) | 2/82 (2.4%) |

Only `idea-2`, `idea-6` and `idea-9` changed, from partially supported to supported.
