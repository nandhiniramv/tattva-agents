# AI Writes Code Faster Than Uber Can Merge It - Preetam Dwivedi & Manjari Akella, Uber

**Channel:** AI Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=hX140a5klW0) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS, 1 item to verify` | **Groundedness:** 95.2% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

Uber's speakers explain how its SubmitQueue merge queue keeps trunk green across large monorepos, and how AI-generated changes pushed request volume up and land times sharply higher. They describe three responses (admission gating, deferrals, conflict relaxation), with conflict relaxation raising throughput by over 50%. They also describe Stovepipe, a post-land validation system with a verified main pointer that covers the risk of landing some changes untested.

[⚠️ Needs Verification: Most of the summary is well grounded, including the volume and land-time increases, the three interventions, the over-50% throughput gain, and Stovepipe with its verified main pointer. However, it says 'some changes' land untested when the speakers said some combinations of changes land untested.]

## Key Ideas

- **Why a merge queue is needed**: Two PRs can each pass CI individually yet break trunk when merged together, because the combination was never tested before merging. ([01:25](https://www.youtube.com/watch?v=hX140a5klW0&t=85s), [02:02](https://www.youtube.com/watch?v=hX140a5klW0&t=122s))
- **SubmitQueue predicts possible futures**: The merge queue considers possible futures on main (A alone, B alone, A and B together) and lands the change that keeps the trunk green as a whole. ([02:45](https://www.youtube.com/watch?v=hX140a5klW0&t=165s), [03:23](https://www.youtube.com/watch?v=hX140a5klW0&t=203s))
- **Target analysis and probabilistic speculation**: Target analysis lets changes touching non-overlapping services be built, tested and merged independently, while probabilistic speculation uses historical build information and change characteristics to predict a success score. ([03:53](https://www.youtube.com/watch?v=hX140a5klW0&t=233s), [04:30](https://www.youtube.com/watch?v=hX140a5klW0&t=270s))
- **Three responses to AI load**: Existing optimizations were insufficient with AI, so they added admission gating to shape incoming traffic, deferrals as a secondary queue to ease developer pain, and conflict relaxation to regain parallelism. ([06:52](https://www.youtube.com/watch?v=hX140a5klW0&t=412s), [07:31](https://www.youtube.com/watch?v=hX140a5klW0&t=451s))
- **Admission gating**: Expensive changes are rejected during peak hours and developers must retry outside peak hours, so the burden hopefully falls on a very small subset of changes and developers. *(hedged)* ([08:50](https://www.youtube.com/watch?v=hX140a5klW0&t=530s))
- **Deferrals**: Instead of being rejected at peak, expensive changes go into a persistent deferred queue and return to the active submit queue once capacity allows, such as after peak hours. ([10:57](https://www.youtube.com/watch?v=hX140a5klW0&t=657s))
- **Target overlap creates connected components**: When requests overlap on targets in a chain, Submit Queue groups them into a single component that must go together, which prevents faster work. ([12:51](https://www.youtube.com/watch?v=hX140a5klW0&t=771s))
- **Conflict relaxation**: Rather than treating any overlap as a binary conflict, relaxation ranks overlaps by strength, keeps the stronger links, and relaxes weaker ones to buy back parallelism based on a config value. ([13:29](https://www.youtube.com/watch?v=hX140a5klW0&t=809s), [14:11](https://www.youtube.com/watch?v=hX140a5klW0&t=851s))
- **Worked example and local assignment at arrival**: In the example, with six changes and a config requiring at least 50% parallelism, dropping the weakest edges turns a serial chain into three queues of two. Edges are decided only when a new request arrives and reused until the next arrival, preserving work scheduled from earlier conflict graphs. ([14:52](https://www.youtube.com/watch?v=hX140a5klW0&t=892s), [15:32](https://www.youtube.com/watch?v=hX140a5klW0&t=932s), [16:59](https://www.youtube.com/watch?v=hX140a5klW0&t=1019s))
- **Trade-off: untested combinations land**: Dropping edges from the conflict graph means some combinations of changes land untested, so main can break and what lands must be validated after landing. ([18:29](https://www.youtube.com/watch?v=hX140a5klW0&t=1109s))
- **Stovepipe and the verified main pointer**: Stovepipe validates every commit that lands on main, detects broken builds, creates a recovery strategy, and manages a verified main pointer marking the last known-good commit. ([19:51](https://www.youtube.com/watch?v=hX140a5klW0&t=1191s), [20:34](https://www.youtube.com/watch?v=hX140a5klW0&t=1234s))
- **Planned improvements and hybrid validation**: Next steps include batching related changes, improving how green status is tagged, and automating fixes and reverts. They combine pre-merge validation where it matters with exhaustive post-landing validation by Stovepipe. ([25:37](https://www.youtube.com/watch?v=hX140a5klW0&t=1537s), [26:14](https://www.youtube.com/watch?v=hX140a5klW0&t=1574s), [24:16](https://www.youtube.com/watch?v=hX140a5klW0&t=1456s))

## Attributed Claims

- Uber has six language-based monorepos with more than 5,000 developers contributing over 36,000 commits and 27,000 PRs every week, with Go being the largest and the focus of scaling challenges. ([00:41](https://www.youtube.com/watch?v=hX140a5klW0&t=41s))
- Requests rose from roughly 90 per hour in January 2026 to 130 per hour by March, about a 44% increase in two months, primarily due to AI-generated changes. *(hedged)* ([05:33](https://www.youtube.com/watch?v=hX140a5klW0&t=333s))
- P95 land times went from 30 minutes at 90 requests per hour to roughly 3 to 4 hours at 130 per hour, keeping trunk green at the cost of developers waiting. *(hedged)* ([06:17](https://www.youtube.com/watch?v=hX140a5klW0&t=377s))
- After admission gating, throughput rose by over 20%, with the land rate going from 130 to about 160 during business hours. ([09:33](https://www.youtube.com/watch?v=hX140a5klW0&t=573s))
- Admission gating makes developers the schedulers, and owners of libraries spanning the whole codebase are particularly affected because their work falls into the expensive bucket. ([09:33](https://www.youtube.com/watch?v=hX140a5klW0&t=573s), [10:16](https://www.youtube.com/watch?v=hX140a5klW0&t=616s))
- Edges are scored with Jaccard scoring that combines overlapping targets and newly introduced dependency edges into a continuous score from 0 to 1, where higher means stronger overlap. ([14:11](https://www.youtube.com/watch?v=hX140a5klW0&t=851s), [14:52](https://www.youtube.com/watch?v=hX140a5klW0&t=892s))
- The final intervention increased throughput by over 50%, from about 160 lines per hour to almost 250 or more at peak hours, while keeping good P95 land times. ([17:40](https://www.youtube.com/watch?v=hX140a5klW0&t=1060s))
- At peak times they achieve roughly 300 lands per hour while keeping P95 land time at 30 minutes, a 233% increase from about 90 lands per hour in January. *(hedged)* ([23:35](https://www.youtube.com/watch?v=hX140a5klW0&t=1415s))

---

## Provenance & Evaluation

- **Video ID:** `hX140a5klW0`
- **Transcript SHA-256:** `01f4b6ca1acfd0dd43e7569299d835019982b5269e05b1113fcbff523aaf6293`
- **Prompt Version:** `2.3`
- **Generated At:** `2026-12-07T08:14:08.238029+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 20/21 (partial=1, unsupported=0)
- **Valid Citations:** 32/32
