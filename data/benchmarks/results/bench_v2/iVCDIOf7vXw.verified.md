# Building a Debugging Agent Harness at Uber - Kriti Dangi

**Channel:** Agentic AI Foundation | **Source:** [YouTube](https://www.youtube.com/watch?v=iVCDIOf7vXw) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

The talk presents Debug Assist, Uber's agentic debugging pipeline that takes issues captured by Wisdom and Healthline through triage, root cause analysis, mitigation, validation, and PR creation. It is built on LangGraph with a mix of deterministic and LLM nodes, a fixed skeleton with runtime-fetched skills and plugins, and guardrails such as turn limits and tracing. The speaker mentions sharing a couple of interesting numbers and plans to scale through domain-owned sub-agents.

## Key Ideas

- **Wisdom and Healthline issue capture**: Wisdom is an in-app bug reporter that captures metadata, logs, and screenshots from a short description, while Healthline automatically captures crashes, hangs, jitters, and performance degradation with logs and stack traces. ([00:36](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=36s), [01:14](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=74s), [01:51](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=111s), [02:32](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=152s))
- **Why production debugging is hard**: Errors are often unclear, engineers must dig through unfamiliar code, and context is scattered across code, logs, configs, and data accessed via many internal tools. ([03:16](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=196s), [03:51](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=231s))
- **End-to-end agentic resolution pipeline**: The pipeline runs from discovery to auto triage, then Debug Assist's deep root cause analysis in under 30 minutes, and finally resolution, aiming for actionable results rather than a data dump. ([05:03](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=303s), [05:42](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=342s))
- **Fixed plan via LangGraph with deterministic nodes**: LangGraph lets the team supply fixed steps instead of relying on the LLM to plan, reducing hallucination. The context collector is a deterministic non-LLM node that avoids context bloat, latency, and cost, and allows pruning of huge logs. ([09:24](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=564s), [09:58](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=598s))
- **Classification and parallel RCA sub agents**: The LLM classification/RCA node categorizes the crash with a confidence score, optionally queries Uber systems via MCP, then fans out parallel sub agents for RCA and consolidates results. ([10:33](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=633s), [11:08](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=668s))
- **Turn limits and model choice as guardrails**: The RCA node uses a lower model (Sonnet) with limited turns, since more than 20 turns generally signals a bad rabbit hole, while the fix node gets the bigger model. ([12:24](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=744s), [12:54](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=774s))
- **Agent validates its own fix**: The agent tries to reproduce the issue with a unit test or a mobile automated end-to-end test on simulators or emulators, increasing confidence before a PR goes to a developer. ([14:00](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=840s), [14:34](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=874s))
- **Shortest-path reproduction and log replay**: The agent reproduces issues the simplest way, starting with a unit test, then integration/component tests, and automation only if needed. Data from user logs such as network strength, battery, and feature flags is mocked into the simulator or emulator before building and uploading an APK or IPA. ([23:02](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1382s), [23:44](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1424s), [24:18](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1458s))
- **Fixed skeleton with pluggable skills**: The agent skeleton never changes; each LLM node gets its business logic from skills and plugins fetched at runtime, so adding a new agent is a matter of crowdsourcing skills. ([15:06](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=906s), [15:44](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=944s))
- **Developer-facing features and feedback loop**: A diff fixer handles small changes via a one-line prompt, Ask AI chat lets developers correct the RCA and feeds back to improve prompts and skills, and open-in-your-machine lets developers open the issue on their own machine or a remote machine from a pool for manual debugging. ([18:03](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1083s), [18:36](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1116s))
- **Constraining and pruning sub-agents**: Max turns act as a health signal, and the offending-commit sub-agent gets known clean and bad versions with history filtered by module and pruned repeatedly rather than full Git history. *(hedged)* ([26:53](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1613s), [27:29](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1649s))
- **Domain extensions for scaling**: They are building domain extensions so domain owners can plug in their own sub-agents and manage their own knowledge bases, since the team provides the harness but does not own the domains. ([28:00](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1680s), [28:39](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1719s))

## Attributed Claims

- Between Healthline and Wisdom, almost 50,000 issues are assigned to engineers each year, 90% are customer impacting, and about 12,000 pagers are sent to engineering teams. ([02:32](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=152s))
- An Uber engineer takes almost 28 days on average to resolve an issue, and a cited Stripe report says developers spend 40% of their time debugging. ([04:25](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=265s))
- In a battery-drain example filed via a brief Wisdom report, Debug Assist produced a fix in about 20 minutes without the developer clicking anything, leaving only review and deployment. ([06:16](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=376s), [06:51](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=411s))
- Because most Uber issues are behind feature flags, the agent uses a feature flag MCP to correlate a crash with a flag and rolls the flag back if the correlation is very strong, mitigating the issue first. ([13:23](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=803s), [14:00](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=840s))
- Almost eight agents run at scale across five mono repos from a single Python mono repo code base packaged as a pex binary, with teams bringing their own specialized skills on the shared harness. ([16:19](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=979s), [16:54](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1014s))
- Uber's skills marketplace has almost 3,000 plugins, which cannot all go into an agent's context, so the agent type parameter limits which skills and plugins are fetched. ([16:54](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1014s), [17:28](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1048s))
- Debug Assist runs on almost 9,000 issues monthly with 50% RCA accuracy versus exact developer fixes, and almost 40% of the remaining half are still in the right direction. ([19:09](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1149s), [19:53](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1193s))
- The PR merge rate rose from 5% a year ago to almost 48%, and Jira resolution time improved almost twofold. ([19:53](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1193s), [20:29](https://www.youtube.com/watch?v=iVCDIOf7vXw&t=1229s))

---

## Provenance & Evaluation

- **Video ID:** `iVCDIOf7vXw`
- **Transcript SHA-256:** `7ab0c8a24d8d2cb58fc5be81f56e5c05ff7a0c22e6df22814add90822ab5fd0e`
- **Prompt Version:** `2.3`
- **Generated At:** `2026-12-07T08:22:31.845272+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 21/21 (partial=0, unsupported=0)
- **Valid Citations:** 41/41
