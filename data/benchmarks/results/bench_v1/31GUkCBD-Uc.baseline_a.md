# Building Closed-Loop Evals for a Multimodal Agent at Scale — Soumya Gupta & Jai Chopra, Uber

**Channel:** AI Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=31GUkCBD-Uc) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 85.0% | **Attribution Accuracy:** 79.4% | **Unsupported Assertions:** 1.3%

## Summary

Uber speakers describe an agentic system for enhancing Uber Eats merchant food photos while preserving authenticity. They detail a pipeline of routing, an editing agent with a QA loop, and flat logging, evaluated with human-labeled golden datasets, pass@K, and recall guardrails. Closed-loop auto-tuning and a generalized 'diagnoser' route feedback from offline, dogfooding, and production loops to the right agents.

## Key Ideas

- **Photo quality gap for small merchants**: Photos are a customer's first impression, but smaller independent merchants lack time, know-how, and budget for professional photography. ([00:58](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=58s), [01:38](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=98s))
- **Authenticity as the central constraint**: Because many consumers distrust AI-generated imagery, edits must remain faithful to the original, preserve merchant brand, and avoid homogenizing looks. ([02:17](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=137s), [02:56](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=176s))
- **Agents between rules and unconstrained creativity**: Rules-based systems are controllable but brittle and unscalable, while agents offer creativity but must be constrained with safety and guardrails. ([04:09](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=249s), [04:43](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=283s))
- **Flat shared logging first**: All agents log to one flat JSON structure so technical and non-technical people can diagnose or aggregate cases, and logging comes first to enable any learning loop. ([05:48](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=348s), [06:25](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=385s))
- **Router evaluated as a classifier with human golden labels**: The router is assessed with a confusion matrix and precision/recall against human labels collected on a representative dataset using objective guidelines. ([07:35](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=455s), [08:36](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=516s))
- **Golden-dataset ship/tune loop**: Agent output is compared to a golden dataset and shipped only if guardrail metrics are met; otherwise it is tuned and re-evaluated. ([09:14](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=554s))
- **Online drift correction with auto-tuning**: Production samples are human-labeled, mismatches trigger a diagnosis agent, and a reflect agent plus synthesize agent retune the config, which ships only if it passes the golden dataset, with observability and rollback. ([10:41](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=641s), [12:08](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=728s), [12:37](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=757s))
- **Iterative enhancement with QA feedback**: A multi-dimensional QA gate either passes an enhanced image or feeds back to the generation prompt for up to K iterations, otherwise the image is not enhanced. ([13:38](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=818s), [14:04](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=844s))
- **Pairwise comparison with product-aligned criteria**: Input and output images are compared pairwise using a definition of 'better' aligned with product, design, policy and legal, covering faithfulness, completeness, naturalness and realism, with yes/no/unsure outputs. ([14:34](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=874s), [15:13](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=913s))
- **Swiss cheese model for final QA**: A final publish-ready QA gate deliberately overlaps upstream checks as layered defense to minimize the chance a failure reaches production. ([17:26](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1046s), [18:02](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1082s))
- **Diagnoser abstraction across feedback loops**: A higher-level diagnoser takes input from any feedback loop (offline, dogfooding, production), decides which agents need optimization, and routes them to fix their configuration. ([18:41](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1121s), [19:12](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1152s))

## Attributed Claims

- The speakers say Uber Eats has roughly a 90 billion run rate per year, is growing 20% year-on-year, operates in 10,000 cities, and is as big as Uber's mobility side. ([00:58](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=58s))
- In the pipeline, the LLM describes the photo and outputs structured data to a router that enhances or skips; enhancement goes to an editing agent looping with a QA agent, and the image is not published if it still fails after several loops. ([05:16](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=316s), [05:48](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=348s))
- Routing's guardrail metric is recall, because the team does not want any bad image to slip through. ([09:14](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=554s))
- Routing errors are costly: enhancing an already good image wastes compute and risks degrading it, while approving an image mismatching its description (six wings vs. 'eight pieces') risks the enhancer hallucinating missing items. ([09:44](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=584s), [10:13](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=613s))
- More sophisticated routers, such as ones sending to smaller lower-latency models, would require an n-by-n confusion matrix rather than a binary one. ([08:05](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=485s))
- Pass@K is the pass rate at the Kth iteration, and ideally it rises with more iterations as more feedback is incorporated. *(hedged)* ([14:04](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=844s))
- Observed enhancement failures include adding shrimp (faithfulness failure), removing a sauce (completeness failure), and an agent oversteering into overly conservative edits, which they describe as reward hacking. ([15:41](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=941s), [16:19](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=979s))
- Dogfooding feedback (thumbs up/down and free-form comments from merchants, design, and product teams) feeds diagnosis, and flagged examples are replayed and benchmarked before a new config version ships; in production, conversion is tracked and sliced by geo, device type, and dish type. ([19:47](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1187s), [20:53](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1253s))

---

## Provenance & Evaluation

- **Video ID:** `31GUkCBD-Uc`
- **Transcript SHA-256:** `0e537c9f6f6e4ece8386167b6ba4fabdac6587b3e176171722569ffd3ea06a80`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T08:29:18.976661+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 17/20 (partial=3, unsupported=0)
- **Valid Citations:** 27/34
