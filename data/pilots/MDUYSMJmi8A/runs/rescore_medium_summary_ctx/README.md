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
