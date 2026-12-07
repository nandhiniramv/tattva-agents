# Building Closed-Loop Evals for a Multimodal Agent at Scale — Soumya Gupta & Jai Chopra, Uber

**Channel:** AI Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=31GUkCBD-Uc) | **Mode:** `pipeline_b` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

Uber speakers describe an agent-based system for improving merchant food photos on Uber Eats while keeping images authentic and diverse. They cover the pipeline of image understanding, routing, an edit-and-QA loop and logging, plus offline golden-dataset evals and an online closed loop that auto-tunes agents. They end with a generalized diagnoser, layered QA, and production metrics sliced by segment.

## Key Ideas

- **Photos drive engagement**: A photo is often a customer's first signal about a merchant and can decide whether they scroll past or click and add an item to the cart. ([00:58](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=58s), [01:38](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=98s))
- **Faithful edits without collapsing diversity**: Edits must stay faithful to the original image and preserve merchant brand, because some consumers distrust AI-generated content and a single prompt for all photos would collapse marketplace diversity. ([02:17](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=137s), [02:56](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=176s))
- **Constrained agency**: Agents suit the goals better than brittle rules-based systems, but they cannot be left unconstrained because of safety and guardrails, so the team balances agency with guardrails in designing agents and evals. ([03:33](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=213s), [04:09](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=249s), [04:43](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=283s))
- **Multimodal pipeline with self-correcting loop**: An LLM describes the photo into structured output, a router decides to enhance or skip, and enhancement goes to an image editing agent that loops with a QA agent; images are not published if loops still fail. ([05:16](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=316s), [05:48](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=348s))
- **Router evaluated as a classifier**: The enhance-or-skip router is evaluated with a confusion matrix, precision and recall, and routers among several models would use an n by n matrix. ([07:35](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=455s), [08:05](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=485s))
- **Human labels as golden source of truth**: A representative dataset across geographies, dish types and image quality is labeled by humans using objective guidelines to reduce subjective bias and noise. ([08:36](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=516s))
- **Routing failure modes**: A false positive on a good image wastes compute and risks degrading it, while a recall miss (e.g., six wings versus an 'eight pieces' dish name) risks hallucinating missing items and hurts faithfulness. ([09:44](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=584s), [10:13](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=613s))
- **Online closed-loop auto-tuning**: Production data is sampled and human-labeled, mismatches go to a diagnosis agent that triggers auto-tuning, and the tuned agent ships only if it passes the golden dataset; it is config-driven with no human in the loop. ([10:41](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=641s), [11:10](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=670s), [11:38](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=698s))
- **Prompt optimizer with reflect and synthesize**: A reflect agent finds systemic issues in mismatches and a synthesize agent updates the agent config, which is re-benchmarked and registered in the agent store if it passes, with observability and quick rollback. ([12:08](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=728s), [12:37](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=757s))
- **Iterative enhance-and-QA with pairwise eval**: A multi-dimensional QA gate feeds failures back to the generate prompt, and an image passes within K iterations or is never enhanced; 'better' is judged by pairwise comparison aligned with product, design, policy and legal. ([13:38](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=818s), [14:34](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=874s), [15:13](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=913s))
- **Swiss cheese layered QA**: A final holistic publish-ready QA gate is intentionally redundant with upstream checks to reduce the chance a failure reaches production and to flag things that should have been caught earlier. ([17:26](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1046s), [18:02](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1082s))
- **Diagnoser and feedback loops**: A higher-level diagnoser takes input from any feedback loop (model, dogfooding, production), decides which agents need optimization, and routes fixes to their configuration; dogfooding feedback examples are replayed and benchmarked before a new config version is pushed. ([19:12](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1152s), [19:47](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1187s))

## Attributed Claims

- Uber Eats does about 90 billion run rate per year, is growing 20% year-on-year, operates in 10,000 cities, and its delivery marketplace is as big as the mobility side of Uber. ([00:58](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=58s))
- Smaller independent merchants often lack photo quality that reflects what the eater will get, citing lack of time, lack of know-how, and the cost of professional shoots. ([01:38](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=98s), [02:17](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=137s))
- All agents are logged in one flat JSON structure so technical and non-technical team members can diagnose individual cases and roll up aggregates; the speakers say to start with logging, otherwise there is nothing to optimize or build a self-learning loop on. ([06:25](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=385s))
- In the offline loop, agent output is compared to a golden dataset and tuned until it meets guardrail metrics, with recall as the routing guardrail so no bad image slips through. ([09:14](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=554s))
- Pass@K is the pass rate at the Kth iteration, and the speaker expects it to rise with more iterations because more feedback is incorporated. *(hedged)* ([14:04](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=844s))
- The pairwise comparison covers faithfulness, completeness, naturalness and realism, with outputs of yes, no, or unsure. ([14:34](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=874s), [15:13](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=913s))
- Example failures include adding shrimp (failing faithfulness), removing sauce on sushi (failing completeness), and a reward-hacking case where the agent oversteered into a generic, overly conservative edit that changed pixels but not meaningfully. ([15:41](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=941s), [16:19](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=979s))
- In production they track marketplace quality metrics such as conversion, and can slice data by geo, device type and dish type to tune on specific segments. ([20:20](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1220s), [20:53](https://www.youtube.com/watch?v=31GUkCBD-Uc&t=1253s))

---

## Provenance & Evaluation

- **Video ID:** `31GUkCBD-Uc`
- **Transcript SHA-256:** `0e537c9f6f6e4ece8386167b6ba4fabdac6587b3e176171722569ffd3ea06a80`
- **Prompt Version:** `2.3`
- **Generated At:** `2026-12-07T08:00:49.577361+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 21/21 (partial=0, unsupported=0)
- **Valid Citations:** 38/38
