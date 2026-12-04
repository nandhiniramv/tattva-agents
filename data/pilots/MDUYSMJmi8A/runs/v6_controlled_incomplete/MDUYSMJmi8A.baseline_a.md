# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `FLAGGED` | **Groundedness:** 53.3% | **Attribution Accuracy:** 44.4% | **Unsupported Claims:** 0.0%

## Summary

Uber’s shared developer infrastructure gives AI agents a way to work across repositories and reuse existing validation and rollout systems. Central gateways standardize access to models and tools, while a context graph helps agents find relevant internal knowledge. Uber uses agents in workflows ranging from coding to support-policy drafting, keeps humans responsible for merge decisions, and measures AI’s impact through end-to-end feature delivery time rather than code volume alone.

## Key Ideas

- **Shared infrastructure for agents**: The host suggests that mature developer platforms give agents a head start, citing Minion’s reuse of Dev Pods and existing validation and rollout systems. *(hedged)* ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s), [1:33:51](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5631s))
- **Centralized model access**: Uber’s Model Gateway exposes open- and closed-weight models through OpenAI- or Anthropic-compatible APIs and centralizes policy checks, usage attribution, and observability. ([23:46](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1426s), [24:18](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1458s))
- **Standardized tool access**: Uber’s MCP Gateway generates default MCP specifications from registered Thrift and Protobuf service contracts and exposes internal and vendor tools through MCP or a CLI. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Portable agent skills**: One installer configures shared skills across supported agent harnesses, and Uber is working on using execution traces to generate patches that improve those skills. ([34:57](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2097s), [35:30](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2130s))
- **Graph-first grounding**: Uber’s assistant uses a context graph to identify relevant domains and services before reading detailed documents; the speaker reports fewer turns and improvements in answer quality, cost, and latency. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [40:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2442s))
- **Planning to pull request**: Uber ties design documents and approvals to project trackers, and Minion can turn a plan or prompt into pull requests across repositories. ([49:15](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2955s), [51:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3103s))
- **Automated checks, human merge decisions**: Agents can run routine validation before opening pull requests, and automated checks flag changes for deeper review, but humans still make every merge decision. ([56:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3371s), [1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- **Getting more from current models**: The speaker suggests that better orchestration, harnesses, and tools could help engineers and agents get more out of existing models. *(hedged)* ([1:22:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4934s), [1:22:46](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4966s))
- **Measuring feature delivery**: Uber uses AI to link related work records and fill in missing tags so it can measure median end-to-end feature delivery time by complexity and identify bottlenecks. ([1:25:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5113s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))

## Attributed Claims

- Uber built shared deployment and observability tooling as it grew from two services to thousands. ([06:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=360s))
- Uber’s context graph links employees to assets they own or contribute to, and Cortana can generate service health reports without expanding a user’s access. ([41:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2471s), [44:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2659s))
- Slate uses trace metadata to route test requests to branch deployments, while Match Guard uses combinations observed in production for pre-deployment regression tests. ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s))
- Shepherd generates module-level migration pull requests, while Wisdom hands engineer-approved bug diagnoses to Minion to draft fixes. ([1:14:24](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4464s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- The speaker estimates that agent-assisted drafting and synthetic evaluations cut support-policy turnaround from weeks to days per policy while retaining human review. *(hedged)* ([1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s), [1:30:07](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5407s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-03T14:39:15.543494+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `2.0`)
- **Supported Items:** 8/15 (partial=7, unsupported=0)
- **Valid Citations:** 12/27
