# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Claims:** 0.0%

## Summary

The video introduces internal developer systems Uber built before AI, including Cadence and Morpheus, and AI foundations such as its MCP Gateway. It also explores how AI could improve each stage of building a feature.

## Key Ideas

- **Centralized model access**: Uber routes model requests through a gateway that exposes an OpenAI- or Anthropic-compatible API. Teams can switch models or vendors while security, policy enforcement, and observability stay centralized. ([20:16](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1216s), [00:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=0s))
- **Gateway for agent tools**: Uber’s MCP Gateway generates default MCP specs from registered Thrift and Protobuf contracts and exposes internal and vendor tools through MCP or a CLI. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Graph-first context retrieval**: Uber’s assistant uses a context graph to identify relevant domains and services before reading documents. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [40:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2442s))
- **Permission-aware operational assistance**: Links among existing queries, tables, and columns help surface endorsed queries. The assistant can inspect a service’s dependencies and storage systems and run queries to produce a 360° health report while preserving users’ existing permissions. ([41:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2505s), [43:52](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2632s))
- **Slate routing and Match Guard**: Slate uses trace metadata to route test requests to the Slate environment. Match Guard derives live combinations from captured requests and can run before deployment in CI/CD. ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s))
- **From diagnosis to proposed fix**: Debugger Assist uses app telemetry and the codebase to propose a root cause. If an engineer accepts the diagnosis and hands it off to Minion, Minion uses that context to create a pull request and attach it to the Jira task. ([1:19:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4752s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- **Feature delivery over code output**: Uber tags pull requests by complexity and work type to understand how much additional throughput goes toward new features. It aims to reduce median feature delivery time by looking for bottlenecks in phases such as product requirements, launch, and rollout. ([1:24:04](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5044s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))

## Attributed Claims

- As Uber grew from roughly two services to thousands, it built shared tooling for deployment, metrics, tracing, and monitoring. *(hedged)* ([06:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=360s), [06:30](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=390s))
- Minion can open pull requests across repositories in the background, and the speaker estimated that it handled about 15% of Uber’s production pull requests at the time. *(hedged)* ([50:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3038s), [51:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3103s))
- Agents can run routine checks with one command before opening a pull request, but every pull request still requires an engineer’s review before merging. ([56:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3371s), [59:10](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3550s))
- Uber turns runbooks used by human support agents into policies that AI agents can follow. The speaker estimated that this work used to take weeks and now takes on the order of days per policy. *(hedged)* ([1:28:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5318s), [1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))
- Capri replays sessions to verify fixes, and automated checks help engineers prioritize which pull requests need deeper review. ([1:32:22](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5542s), [1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- Uber built its Minions cloud agents by reusing almost all the infrastructure behind its 2017 Dev Pods, along with existing validation and rollout systems. ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s), [1:33:51](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5631s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-03T14:00:19.864697+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `2.0`)
- **Supported Items:** 14/14 (partial=0, unsupported=0)
- **Valid Citations:** 26/26
