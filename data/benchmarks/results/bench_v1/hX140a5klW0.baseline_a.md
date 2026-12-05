# AI Writes Code Faster Than Uber Can Merge It - Preetam Dwivedi & Manjari Akella, Uber

**Channel:** AI Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=hX140a5klW0) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 85.7% | **Attribution Accuracy:** 80.7% | **Unsupported Assertions:** 2.5%

## Summary

Uber's Go-heavy monorepos rely on SubmitQueue, a merge queue that keeps trunk green by speculating on possible states of main. AI-generated changes raised request volume and pushed P95 land times to 3-4 hours, so the speakers added admission gating, deferrals, and conflict relaxation. Relaxation lets some untested combinations land, so Stovepipe validates landed commits after the fact using a verified main pointer. The speakers report peak throughput of roughly 300 lands per hour with P95 land time held at 30 minutes.

## Key Ideas

- **Why a merge queue is needed**: Two PRs can each pass CI independently yet break trunk when combined, because the combination was never tested. ([01:25](https://www.youtube.com/watch?v=hX140a5klW0&t=85s), [02:02](https://www.youtube.com/watch?v=hX140a5klW0&t=122s))
- **Speculating on possible futures of main**: SubmitQueue predicts possible states of main (A alone, B alone, A and B combined) and lands changes so trunk stays green. ([02:45](https://www.youtube.com/watch?v=hX140a5klW0&t=165s), [03:23](https://www.youtube.com/watch?v=hX140a5klW0&t=203s))
- **Target analysis and probabilistic speculation**: Changes touching non-overlapping services can be built, tested and merged independently, and historical build data yields a success score per change used to prioritize likely-needed builds. ([03:53](https://www.youtube.com/watch?v=hX140a5klW0&t=233s), [04:30](https://www.youtube.com/watch?v=hX140a5klW0&t=270s))
- **Admission gating**: Incoming requests are classified as small or expensive (for example by number of targets touched), and during peak hours expensive ones are rejected so small changes can enter the active queue, leaving developers to retry later. ([07:31](https://www.youtube.com/watch?v=hX140a5klW0&t=451s), [08:50](https://www.youtube.com/watch?v=hX140a5klW0&t=530s))
- **Deferrals**: Expensive changes go into a persistent deferred queue and are released automatically to the active queue when capacity allows, such as after peak hours. ([10:57](https://www.youtube.com/watch?v=hX140a5klW0&t=657s))
- **Target overlap serializes work**: Requests overlapping on targets in a chain are grouped into one connected component that must land together, which blocks parallelism. ([12:51](https://www.youtube.com/watch?v=hX140a5klW0&t=771s))
- **Conflict relaxation**: Rather than treating any overlap as a binary conflict, relaxation ranks overlap strength, keeps stronger links and drops weaker ones to regain parallelism based on a configured value. ([13:29](https://www.youtube.com/watch?v=hX140a5klW0&t=809s), [14:11](https://www.youtube.com/watch?v=hX140a5klW0&t=851s))
- **Assign edges once at arrival**: Edges are computed and fixed only when a new request arrives, rather than recomputing the conflict graph globally, which would introduce instability as requests enter and exit. ([16:15](https://www.youtube.com/watch?v=hX140a5klW0&t=975s), [16:59](https://www.youtube.com/watch?v=hX140a5klW0&t=1019s))
- **Trade-off: untested combinations can break main**: Dropping edges means some combinations land untested, so main can break and landed changes must be validated afterward. ([18:29](https://www.youtube.com/watch?v=hX140a5klW0&t=1109s))
- **Stovepipe and verified main pointer**: Stovepipe validates every commit landing on main and maintains a 'verified main' pointer at the last known-good commit, validating the range of commits since then and advancing the pointer when the build passes. ([19:51](https://www.youtube.com/watch?v=hX140a5klW0&t=1191s), [20:34](https://www.youtube.com/watch?v=hX140a5klW0&t=1234s))
- **Manual recovery and planned improvements**: On-call is paged to prepare, review and land a fix or revert through Submit Queue, after which Stovepipe revalidates. Future work includes batching related changes, per-service green status, and automating fixes and reverts. ([22:58](https://www.youtube.com/watch?v=hX140a5klW0&t=1378s), [24:16](https://www.youtube.com/watch?v=hX140a5klW0&t=1456s))
- **Hybrid validation approach**: Uber validates what matters before merge, relaxes checks where a later hit is acceptable, and runs exhaustive validation post-landing to balance speed and trunk validity. ([26:14](https://www.youtube.com/watch?v=hX140a5klW0&t=1574s))

## Attributed Claims

- Uber has six language-based monorepos with more than 5,000 developers contributing over 36,000 commits and 27,000 PRs weekly; Go is the largest and hardest to scale. ([00:41](https://www.youtube.com/watch?v=hX140a5klW0&t=41s))
- Requests rose from roughly 90 per hour in January 2026 to 130 per hour by March (about 44%), which the speaker attributes primarily to AI-generated changes. *(hedged)* ([05:33](https://www.youtube.com/watch?v=hX140a5klW0&t=333s))
- At the higher load, P95 land times grew from 30 minutes to roughly 3-4 hours, with trunk kept green but developers waiting much longer. *(hedged)* ([06:17](https://www.youtube.com/watch?v=hX140a5klW0&t=377s))
- Admission gating raised throughput by over 20%, from 130 to about 160 lands per hour during business hours, but made developers effectively the schedulers. ([09:33](https://www.youtube.com/watch?v=hX140a5klW0&t=573s))
- Deferrals spare developers from hunting for a submission window, but they still wait the same amount of time for their expensive change to land. ([11:38](https://www.youtube.com/watch?v=hX140a5klW0&t=698s))
- Edges are scored with a Jaccard-based score combining overlapping targets and newly introduced dependency edges into a 0–1 value, where higher means stronger overlap. ([14:11](https://www.youtube.com/watch?v=hX140a5klW0&t=851s), [14:52](https://www.youtube.com/watch?v=hX140a5klW0&t=892s))
- In the example, dropping the two weakest edges (B–C and D–E) turns a serial chain of six requests into three connected components of two requests each, satisfying a 50% parallelism config. ([14:52](https://www.youtube.com/watch?v=hX140a5klW0&t=892s), [15:32](https://www.youtube.com/watch?v=hX140a5klW0&t=932s))
- The final intervention increased throughput by over 50%, from about 160 to almost 250 or more lines per hour at peak, and overall peak reached roughly 300 lands per hour with P95 land time at 30 minutes (a 233% increase from about 90 in January). *(hedged)* ([17:40](https://www.youtube.com/watch?v=hX140a5klW0&t=1060s), [23:35](https://www.youtube.com/watch?v=hX140a5klW0&t=1415s))

---

## Provenance & Evaluation

- **Video ID:** `hX140a5klW0`
- **Transcript SHA-256:** `01f4b6ca1acfd0dd43e7569299d835019982b5269e05b1113fcbff523aaf6293`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T08:40:46.656850+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 18/21 (partial=3, unsupported=0)
- **Valid Citations:** 25/31
