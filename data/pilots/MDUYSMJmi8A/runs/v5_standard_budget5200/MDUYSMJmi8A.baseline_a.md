# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `FLAGGED` | **Groundedness:** 63.6% | **Attribution Accuracy:** 41.2% | **Unsupported Claims:** 0.0%

## Summary

Uber built on its shared engineering infrastructure to centralize access to AI models and tools and ground assistants in internal context without expanding user permissions. Its coding agents can produce pull requests, and branch deployments let engineers test changes against captured traffic, while humans retain control over merges. Uber looks beyond code volume to measure feature delivery and also applies agents to support-policy work.

## Key Ideas

- **Centralized model access**: Uber’s Model Gateway provides OpenAI- or Anthropic-compatible APIs across vendors while centralizing security, policy enforcement, and observability. ([20:16](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1216s), [22:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1363s))
- **Unified tool access**: Uber generates default MCP specifications from registered Thrift and Protobuf contracts and exposes internal and vendor tools through one gateway accessible via MCP or CLI. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Permission-aware assistance**: Uber’s context graph helps Cortana find relevant services and documents, and Cortana can generate service health reports without expanding user permissions. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [44:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2659s))
- **Branch testing with traffic replay**: Slate uses Jaeger trace baggage to route test requests to branch deployments, where engineers can replay captured requests and compare the results with the originals. ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s), [1:09:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4184s))
- **Feature delivery over code volume**: Uber uses AI to group and tag work records so it can measure median end-to-end feature cycle time by complexity rather than relying on code volume. ([1:24:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5076s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))
- **Coordinating parallel agents**: Running agents in parallel makes clear specifications and constraints, cross-session tracking, and quick checks for code smells more important. ([1:27:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5231s), [1:27:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5261s))
- **Automated triage, human merges**: Automated checks, many powered by AI, flag pull requests that need closer attention, but humans make every merge decision. ([1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))

## Attributed Claims

- Minion V2 turns plans or prompts into pull requests across repositories. ([51:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3074s))
- The speaker reported that agents draft policies from support runbooks and automate configuration, testing, and API discovery, cutting turnaround from weeks to roughly days per policy. *(hedged)* ([1:29:09](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5349s), [1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))
- Uber built its Minions cloud agents by reusing almost all of the infrastructure behind its 2017 Dev Pods cloud development environments. ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-03T14:31:40.724366+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `2.0`)
- **Supported Items:** 7/11 (partial=4, unsupported=0)
- **Valid Citations:** 7/17
