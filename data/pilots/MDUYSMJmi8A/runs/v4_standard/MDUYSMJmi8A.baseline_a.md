# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `FLAGGED` | **Groundedness:** 73.7% | **Attribution Accuracy:** 50.0% | **Unsupported Claims:** 0.0%

## Summary

Uber built shared engineering infrastructure as it scaled from two services to thousands, then reused that foundation for AI agents. Model and tool gateways standardize access, while cloud workspaces and shared context connect planning, coding, and validation across repositories. The video also covers how Uber measures feature delivery and uses agents for maintenance and support work while retaining human review and merge decisions.

## Key Ideas

- **Shared engineering foundations**: As Uber grew from two services to thousands, it built shared tooling for deployment, metrics, tracing, and monitoring. ([06:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=360s), [06:30](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=390s))
- **Cloud workspaces for agents**: Uber evolved monorepo-specific Dev Pods with preinstalled tools and cached builds into a shared workspace where agents can read context and open pull requests across repositories. ([17:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1033s), [17:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1061s))
- **Model Gateway**: Uber routes requests across model vendors through OpenAI- or Anthropic-compatible APIs, centralizing policy enforcement and observability. ([20:16](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1216s), [24:18](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1458s))
- **MCP Gateway**: Uber exposes internal and vendor tools through one gateway that agents can access via MCP or a CLI. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Graph-first grounding**: Uber’s assistant consults a context graph to identify relevant domains and services before reading documents. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [40:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2442s))
- **Shared engineering context**: Uber links design documents, approvals, and project trackers to connect specifications to execution. ([48:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2922s))
- **Production-informed validation**: Uber combines branch staging with regression checks based on combinations observed in production. ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s))
- **Human control of merges**: Automated checks, many powered by AI, flag pull requests for deeper review, but humans still make every merge decision. ([1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- **Getting more from current models**: The speaker thinks better orchestration, agent harnesses, and tools could help engineers and agents get more out of existing models. *(hedged)* ([1:22:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4934s), [1:22:46](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4966s))
- **Measuring feature delivery**: Uber tracks median end-to-end feature delivery time by complexity to identify bottlenecks rather than using code volume as a measure of delivery. ([1:25:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5113s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))
- **Platform reuse as an adoption advantage**: The host suggests that established developer platforms may ease agent adoption, pointing to Uber’s reuse of existing validation and rollout systems. *(hedged)* ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s), [1:33:51](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5631s))

## Attributed Claims

- Uber generates default MCP specifications from registered Thrift and Protobuf contracts. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- Cortana uses operational context to report on service health without expanding the user’s permissions. ([44:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2659s))
- Slate uses Jaeger trace metadata to route test traffic to branch deployments. ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s))
- Shepherd groups module-level migration pull requests into campaigns, while Fox opens weekly maintenance pull requests for enrolled services. ([1:14:58](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4498s), [1:16:01](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4561s))
- Engineers can replay a bug report’s original network responses on a test device, and Minion can turn an engineer-approved diagnosis into a Jira-linked pull request. ([1:20:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4843s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- Uber uses AI to group related work records and fill in missing tags for feature-delivery measurement. ([1:25:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5113s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))
- The speaker estimates that using agents to turn support runbooks into policies reduced turnaround from weeks to days per policy, with human review retained. *(hedged)* ([1:28:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5318s), [1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-03T13:55:50.707160+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `2.0`)
- **Supported Items:** 14/19 (partial=5, unsupported=0)
- **Valid Citations:** 16/32
