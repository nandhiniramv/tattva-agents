# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Claims:** 0.0%

## Summary

Uber built its AI stack on existing developer and machine learning platforms, centralizing access to models, tools, and reusable agent skills. A company context graph helps assistants find relevant engineering information, while coding agents turn plans and bug diagnoses into pull requests that engineers validate and approve. Uber tracks feature delivery rather than code volume and is also using agents to draft customer support policies.

## Key Ideas

- **Cloud workspaces for coding agents**: The speaker’s team built on its cloud dev pods for individual monorepos by creating a “mega dev pod” with all its repositories, where coding agents can inspect context and open pull requests across repositories. *(hedged)* ([17:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1033s), [17:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1061s))
- **Reusable agent skills**: Uber distributes most agent skills through a marketplace that is automatically installed for everyone. Adding a skill updates the configuration across agent harnesses, so users can switch harnesses without reinstalling it. *(hedged)* ([38:09](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2289s), [34:57](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2097s))
- **Graph-first grounding**: Uber’s assistant first uses the context graph to identify the domain and services relevant to a question, then can read documents for more detail. The graph links people to the design documents they wrote and the incidents they managed. *(hedged)* ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [39:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2381s))
- **Bug reports to proposed fixes**: Debugger Assist uses telemetry and source code to propose a root cause for engineer review, then Minion drafts a fix and links the pull request to Jira. ([1:19:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4752s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- **Human control over merges**: Automated checks flag pull requests for deeper review, but engineers make every merge decision. ([59:10](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3550s), [1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- **Measuring feature delivery**: Uber uses AI to group related work and fill in missing tags so it can measure median end-to-end feature cycle time by complexity and check for bottlenecks in the product requirements, launch, or rollout phases. ([1:25:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5113s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))
- **Support policies for AI agents**: The speaker estimates that turning human support runbooks into policies AI agents can follow now takes days rather than weeks. *(hedged)* ([1:28:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5318s), [1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))

## Attributed Claims

- Uber’s Model Gateway exposes models from multiple vendors through OpenAI- or Anthropic-compatible APIs and uses AI Guard to check responses for sensitive content. ([22:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1363s), [23:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1394s))
- Uber generates default MCP tool specifications from registered Thrift and Protobuf interfaces and exposes internal and vendor tools through a common gateway. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [31:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1905s))
- Minion V2 can execute a plan or run a simple prompt on its own, and it can generate one or more pull requests across repositories. It can also use the context of a Slack thread to create a pull request. *(hedged)* ([51:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3074s), [52:50](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3170s))
- When a designated test account reaches the service under test, its request goes to the Slate instance running that branch. The broader testing setup also supports capturing and replaying production requests. ([1:01:17](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3677s), [1:11:25](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4285s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.0`
- **Generated At:** `2026-12-03T10:44:07.039815+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `1.0`)
- **Supported Items:** 11/11 (partial=0, unsupported=0)
- **Valid Citations:** 22/22
