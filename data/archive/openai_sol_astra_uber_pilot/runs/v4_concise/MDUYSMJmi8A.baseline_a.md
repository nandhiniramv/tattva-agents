# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `FLAGGED` | **Groundedness:** 64.3% | **Attribution Accuracy:** 46.2% | **Unsupported Claims:** 0.0%

## Summary

Uber’s investments in shared infrastructure helped it grow from two services to thousands and laid the groundwork for its internal AI stack. The video explains how Uber standardizes access to models and tools, grounds assistants in a context graph, and uses existing developer infrastructure to let agents propose and validate changes while engineers retain merge authority. Uber measures AI’s impact on end-to-end feature delivery rather than just code output.

## Key Ideas

- **Centralized model access**: Uber routes model requests through OpenAI- or Anthropic-compatible APIs so teams can switch models or vendors while security, policy enforcement, and observability stay centralized. ([20:16](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1216s), [24:18](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1458s))
- **Gateway for agent tools**: Uber’s MCP Gateway generates default MCP specs from registered Thrift and Protobuf contracts and exposes internal and vendor tools through MCP or a CLI. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Graph-first context retrieval**: Uber’s assistant uses a context graph to identify relevant domains and services before reading documents. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [40:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2442s))
- **Permission-aware operational assistance**: Agents follow graph links to find endorsed queries, while Cortana uses operational data to generate service health reports without expanding users’ access. ([41:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2505s), [44:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2659s))
- **Staging and production replay**: Slate uses trace metadata to route test traffic to branch deployments, while Match Guard checks for regressions before deployment using combinations observed in production. ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s))
- **From diagnosis to proposed fix**: Debugger Assist uses telemetry and code to propose a root cause; if an engineer accepts the diagnosis, Minion uses that context to create a Jira-linked pull request. ([1:18:40](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4720s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- **Feature delivery over code output**: Uber tracks whether more pull requests go toward features and uses AI to group and tag work records so it can measure median end-to-end feature delivery time by complexity. ([1:24:04](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5044s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))

## Attributed Claims

- As Uber grew from two services to thousands, it built shared tooling for deployment, metrics, tracing, and monitoring. ([06:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=360s), [06:30](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=390s))
- Minion can open pull requests across repositories in the background, and the speaker estimated that it handled about 15% of Uber’s production pull requests at the time. *(hedged)* ([50:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3038s), [51:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3103s))
- Agents can run routine checks with one command before opening a pull request, but every pull request still requires an engineer’s review before merging. ([56:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3371s), [59:10](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3550s))
- Uber uses agents to draft policies from support runbooks, and the speaker estimated that turnaround fell from weeks to days per policy. *(hedged)* ([1:28:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5318s), [1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))
- Capri replays sessions to verify fixes, and automated checks help engineers prioritize which pull requests need deeper review. ([1:32:22](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5542s), [1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- Uber built its Minions cloud agents by reusing almost all the infrastructure behind its 2017 Dev Pods, along with existing validation and rollout systems. ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s), [1:33:51](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5631s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-03T14:00:19.864697+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `2.0`)
- **Supported Items:** 9/14 (partial=5, unsupported=0)
- **Valid Citations:** 12/26
