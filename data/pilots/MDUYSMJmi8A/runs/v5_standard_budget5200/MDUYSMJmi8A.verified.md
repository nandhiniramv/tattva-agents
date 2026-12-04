# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Claims:** 0.0%

## Summary

Uber built on its existing developer infrastructure to help engineers ship software with AI agents. Slate lets engineers deploy a working branch to its own instance. For some of Uber’s most complex platforms, Capture Replay can capture real production traffic with a single middleware component.

## Key Ideas

- **Centralized model access**: Uber’s Model Gateway provides OpenAI- or Anthropic-compatible APIs across vendors while centralizing security, policy enforcement, and observability. ([20:16](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1216s), [22:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1363s))
- **Unified tool access**: Uber could use its registry of Thrift and Protobuf contracts to generate default MCP specifications. It exposes internal and vendor tools through the same MCP Gateway, with access via either MCP or CLI. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Permission-aware assistance**: The assistant uses the context graph to identify the services a question is about and guide which documents it reads. It preserves the user’s existing permissions, so data the user couldn’t already access remains inaccessible. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [44:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2659s))
- **Slate request routing and replay**: Slate adds the test account and services under test to Jaeger trace baggage so the service mesh can route test requests. Engineers can replay a captured request in their Slate environment and compare the result with the original. ([1:04:54](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3894s), [1:09:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4184s))
- **Feature PRs alongside code volume**: Uber categorizes pull requests by complexity and type and tracks the share of feature PRs alongside code volume. The speaker describes looking for bottlenecks in the product requirements, launch, and rollout phases to identify where investment could help Uber ship more features per half-year. ([1:24:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5076s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))
- **Coordinating parallel agents**: Running agents in parallel makes clear specifications and constraints, cross-session tracking, and quick checks for code smells more important. ([1:27:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5231s), [1:27:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5261s))
- **Automated triage, human merges**: Automated checks, many powered by AI, flag pull requests that need closer attention, but humans make every merge decision. ([1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))

## Attributed Claims

- Minion V2 turns plans or prompts into pull requests across repositories. ([51:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3074s))
- The speaker said agents can create an initial policy draft and that the workflow automates configuration setup, manual testing, and finding the right APIs. Work that used to take weeks now takes on the order of days per policy. *(hedged)* ([1:29:09](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5349s), [1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))
- Uber built its Minions cloud agents by reusing almost all of the infrastructure behind its 2017 Dev Pods cloud development environments. ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-03T14:31:40.724366+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `2.0`)
- **Supported Items:** 11/11 (partial=0, unsupported=0)
- **Valid Citations:** 17/17
