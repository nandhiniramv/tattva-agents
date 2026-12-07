# Judge-agreement labelling instructions

Label each row of `sheet.csv` using only what is said in the video. Open `video_link` to
watch around the cited moment; `cited_passages` are the transcript passages the note cites
and `other_passages` are further passages that may be relevant (both can be incomplete, so
check the video when unsure). Do not look at `key.json` until you have finished.

**human_verdict** (one of; shorthand s / p / u / c is accepted):

- `supported`: every detail (facts, numbers, denominators, speaker, modality) matches.
- `partially_supported`: the topic is there, but a number, qualifier, speaker or modality is
  distorted or missing, or only part of the statement is backed.
- `unsupported`: the statement introduces facts not said in the video.
- `contradicted`: the statement conflicts with what was said.

Also treat dropped hedging ("I think", "roughly", "at the time" stated as certain) as at best
`partially_supported`.

**human_citation_supports** (ideas and claims only; leave blank for summaries): `yes` if the
`cited_passages` themselves directly support every part of the statement, else `no`.

Leave `human_verdict` blank to skip a row; skipped rows are not scored.
