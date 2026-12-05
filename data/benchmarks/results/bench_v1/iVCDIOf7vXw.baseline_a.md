# Building a Debugging Agent Harness at Uber - Kriti Dangi

**Channel:** Agentic AI Foundation | **Source:** [YouTube](https://www.youtube.com/watch?v=iVCDIOf7vXw) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 81.0% | **Attribution Accuracy:** 89.2% | **Unsupported Assertions:** 0.0%

## Summary

Kriti Dangi presents Uber's Debug Assist, a LangGraph-based debugging agent harness that takes bug reports from Wisdom and Healthline through triage, root cause analysis, mitigation, fix, and validation. The design mixes deterministic and LLM nodes, uses guardrails such as turn limits and curated context, and runs as a shared harness with pluggable skills. She reports impact metrics such as RCA accuracy and PR merge rate, and discusses reproduction, tracing, and plans to scale sub-agents.

## Key Ideas

- **Wisdom and Healthline bug capture**: Wisdom is an in-app reporter with natural-language descriptions plus metadata, logs and screenshots, while Healthline automatically captures crashes, hangs and performance issues with full stack traces. ([00:36](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=36s), [01:51](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=111s))
- **Why production debugging is hard**: Errors are unclear, engineers must dig through unfamiliar code, and context is scattered across many internal tools. ([03:16](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=196s), [03:51](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=231s))
- **End-to-end actionable resolution pipeline**: The pipeline runs from discovery through auto-triage and RCA to resolution, aiming for actionable outcomes rather than data dumps. ([05:03](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=303s), [05:42](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=342s))
- **Fixed plan via LangGraph**: LangGraph lets the team predefine steps and bypass the agent's own planning, reducing hallucination by controlling the plan. ([08:45](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=525s), [09:24](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=564s))
- **Deterministic context collector**: Data fetching is a non-LLM node to avoid context bloat, latency and cost, and to prune huge logs before the agent sees them. ([09:58](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=598s), [10:33](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=633s))
- **Model choice and turn limits as guardrails**: RCA uses the smaller Sonnet model with limited turns, since over 20 turns usually signals a wrong path, while the fix node uses a bigger model for the large codebase. ([12:24](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=744s), [12:54](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=774s))
- **Mitigation via feature flag rollback**: The agent correlates the issue with a feature flag via MCP and rolls it back if the correlation is strong. ([13:23](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=803s), [14:00](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=840s))
- **Self-validation of fixes**: A validation stage reproduces the issue with a unit test or mobile end-to-end test to raise confidence before handing the PR to a developer. ([14:00](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=840s), [14:34](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=874s))
- **Fixed skeleton with pluggable skills**: The agent skeleton never changes; business logic lives in skills and plugins fetched at runtime, so new agents mostly require crowdsourced skills. ([15:06](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=906s), [15:44](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=944s))
- **Developer-facing feedback features**: The diff fixer, Ask AI chat and one-click preconfigured environments let developers refine fixes, correct the RCA, and feed corrections back into prompts and skills. ([18:03](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1083s), [18:36](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1116s))
- **Simplest reproduction path and emulator mocking**: The agent tries a unit test first, then integration or automation tests, and mocks logged user conditions in simulators or emulators for environment-dependent bugs. ([23:02](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1382s), [23:44](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1424s))
- **Controlling sub-agents via tracing, turns and curated inputs**: Tracing gives visibility into sub-agents and tools, max turns bound behavior, and sub-agents get curated context such as known good and bad versions and module-filtered commits. ([26:19](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1579s), [27:29](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1649s))

## Attributed Claims

- Between Healthline and Wisdom, almost 50,000 issues are assigned to engineers each year, 90% are customer impacting, and about 12,000 pagers are sent to engineering teams. ([02:32](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=152s))
- An Uber engineer takes almost 28 days on average to resolve an issue, and a Stripe report says developers spend 40% of their time debugging. ([04:25](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=265s))
- In the battery drain demo, Debug Assist produced a fix in about 20 minutes with no clicks from a brief Wisdom report, leaving only review and deploy to the developer. ([06:16](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=376s), [06:51](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=411s))
- The RCA node classifies the crash, assigns a confidence score, queries Uber systems via MCP, and fans out parallel sub agents such as breadcrumb analysis and crash correlation. ([11:08](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=668s), [11:46](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=706s))
- About eight agents run across five mono repos from a single Python mono repo codebase packaged as a pex binary. *(hedged)* ([16:19](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=979s), [16:54](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1014s))
- Uber's skills marketplace has almost 3,000 plugins, and the agent type parameter limits what is loaded to avoid overwhelming the agent's context. ([17:28](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1048s))
- Debug Assist runs on almost 9,000 issues monthly, with RCA accuracy of 50% versus exact developer fixes and almost 40% of the remainder pointing in the right direction. ([19:09](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1149s), [19:53](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1193s))
- The PR merge rate rose from 5% a year ago to almost 48%, and Jira resolution time improved almost twofold. ([19:53](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1193s), [20:29](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1229s))

---

## Provenance & Evaluation

- **Video ID:** `iVCDIOf7vXw`
- **Transcript SHA-256:** `7ab0c8a24d8d2cb58fc5be81f56e5c05ff7a0c22e6df22814add90822ab5fd0e`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T09:00:15.704820+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 17/21 (partial=4, unsupported=0)
- **Valid Citations:** 33/37
