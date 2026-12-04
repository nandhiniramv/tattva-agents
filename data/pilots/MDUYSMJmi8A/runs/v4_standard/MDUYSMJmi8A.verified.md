# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Claims:** 0.0%

## Summary

The video covers Uber’s pre-AI developer systems, including Michelangelo and Cadence, and newer AI foundations such as the MCP Gateway and AI Guard. It also introduces Slate, which lets engineers deploy their working branch to a dedicated instance.

## Key Ideas

- **Shared engineering foundations**: As Uber grew from about two services to thousands of services, it built internal tooling for deployment, metrics, tracing, and monitoring. *(hedged)* ([06:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=360s), [06:30](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=390s))
- **Cloud workspaces for agents**: Uber evolved monorepo-specific Dev Pods with preinstalled tools and cached builds into a shared workspace where agents can read context and open pull requests across repositories. ([17:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1033s), [17:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1061s))
- **Model Gateway**: Uber routes requests across model vendors through OpenAI- or Anthropic-compatible APIs, centralizing policy enforcement and observability. ([20:16](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1216s), [00:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=0s))
- **MCP Gateway**: Uber exposes internal and vendor tools through one gateway that agents can access via MCP or a CLI. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Graph-first grounding**: Uber’s assistant consults a context graph to identify relevant domains and services before reading documents. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [40:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2442s))
- **Shared engineering context**: Uber links design documents, approvals, and project trackers to connect specifications to execution. ([48:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2922s))
- **Slate test routing and Match Guard validation**: Uber routes test requests to Slate environments. Separately, Match Guard can check proposed changes against combinations observed in live traffic before deployment. ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s))
- **Human control of merges**: Automated checks, many powered by AI, flag pull requests for deeper review, but humans still make every merge decision. ([1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- **Getting more from current models**: The speaker thinks better orchestration, agent harnesses, and tools could help engineers and agents get more out of existing models. *(hedged)* ([1:22:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4934s), [1:22:46](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4966s))
- **Measuring feature delivery**: Uber tracks median end-to-end feature delivery time by feature complexity to identify bottlenecks. ([1:25:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5113s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))
- **Platform reuse as an adoption advantage**: The host suggests that established developer platforms may ease agent adoption, pointing to Uber’s reuse of existing validation and rollout systems. *(hedged)* ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s), [1:33:51](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5631s))

## Attributed Claims

- Uber generates default MCP specifications from registered Thrift and Protobuf contracts. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- Cortana uses operational context to report on service health without expanding the user’s permissions. ([43:52](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2632s), [44:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2659s))
- Slate uses Jaeger trace baggage to route traffic for pinned test accounts to branch deployments in staging. ([1:04:54](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3894s), [1:04:23](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3863s))
- Shepherd automates migration changes across modules, while Fox lets Uber services enroll in code maintenance skills such as dead code cleanup, performance analysis, and noisy log cleanup. ([1:14:24](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4464s), [1:15:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4529s))
- Engineers can replay a bug report’s original network responses on a test device, and Minion can turn an engineer-approved diagnosis into a Jira-linked pull request. ([1:20:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4843s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- Uber uses AI to group related work records and fill in missing tags for feature-delivery measurement. ([1:25:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5113s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))
- The speaker estimates that turning a customer-support runbook into a policy an AI agent can follow used to take weeks and now takes on the order of days per policy. *(hedged)* ([1:28:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5318s), [1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-03T13:55:50.707160+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `2.0`)
- **Supported Items:** 19/19 (partial=0, unsupported=0)
- **Valid Citations:** 34/34
