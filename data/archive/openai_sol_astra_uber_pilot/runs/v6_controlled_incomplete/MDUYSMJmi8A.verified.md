# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `FLAGGED` | **Groundedness:** 80.0% | **Attribution Accuracy:** 77.8% | **Unsupported Claims:** 60.0%

## Summary

Uber works on AI agents for engineers and other teams. Its internal systems include the MCP Gateway and Slate, which lets developers deploy the branch they’re working on to its own instance. The host observes that agents appear to validate their own work.

## Key Ideas

- **Shared infrastructure for agents**: The host suggests that developer platforms built before AI can give agents a head start: Uber reused almost all of its Dev Pod infrastructure to build Minions, and agents can use existing software validation and safe rollout systems as tools or feedback loops. *(hedged)* ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s), [1:33:51](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5631s))
- **Centralized model access**: Uber’s Model Gateway is a single entry point for all model requests, providing access to open- and closed-weight models through OpenAI- or Anthropic-compatible APIs. This shared request path enables audit logging, session tracing, and tracking of billing and cache rates. ([00:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=0s), [24:18](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1458s))
- **Standardized tool access**: Uber’s MCP Gateway generates default MCP specifications from registered Thrift and Protobuf service contracts and exposes internal and vendor tools through MCP or a CLI. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Portable agent skills**: One installer configures shared skills across supported agent harnesses, and Uber is working on using execution traces to generate patches that improve those skills. ([34:57](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2097s), [35:30](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2130s))
- **Graph-first grounding**: Uber’s assistant uses a context graph to identify relevant domains and services before reading detailed documents; the speaker reports fewer turns and improvements in answer quality, cost, and latency. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [40:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2442s))
- **From project specs to pull requests**: Uber links project specs to Jira or Linear so teams can trace how projects were executed. Minion can generate one or more pull requests across repositories from a plan and spec. ([49:15](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2955s), [51:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3103s))
- **Automated checks, human merge decisions**: Agents can run routine validation before opening pull requests, and automated checks flag changes for deeper review, but humans still make every merge decision. ([56:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3371s), [1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- **Getting more from current models**: The speaker suggests that better orchestration, harnesses, and tools could help engineers and agents get more out of existing models. *(hedged)* ([1:22:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4934s), [1:22:46](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4966s))
- **Measuring feature delivery**: Uber uses AI to link related work records and fill in missing tags so it can measure median end-to-end feature delivery time by complexity and identify bottlenecks. ([1:25:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5113s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))

## Attributed Claims

- During its hypergrowth phase, Uber invested in deployment and observability tooling to help its teams keep up with business growth. ([06:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=360s))
- Uber’s context graph links employees to assets they manage and design documents they contribute to. The system preserves existing user permissions, so users can only access data they already have permission to see. ([41:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2471s), [44:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2659s))
- The mesh uses propagated trace metadata to route test requests to Slate environments. Match Guard uses live combinations derived from captured requests to check pull requests before deployment in CI/CD. `⚠️ Needs verification` ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s))
- Shepherd automatically creates a pull request for each module in a migration. When an engineer approves a root cause and requests a fix, Minion uses the available context to create a pull request. `⚠️ Needs verification` ([1:14:24](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4464s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- The speaker estimates that testing and identifying the right APIs and properties used to take weeks and now takes on the order of days per policy. They suggest synthetic evaluations could speed deployment and verification, and say the proposed automated workflow needs guardrails and human verification steps. *(hedged)* `⚠️ Needs verification` ([1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s), [1:30:07](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5407s))

## ⚠️ Needs Verification

The following statements remained uncertain after bounded revision and should be checked against the linked video timestamps:

- **claim-3** ([1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s)): The mesh uses propagated trace metadata to route test requests to Slate environments. Match Guard uses live combinations derived from captured requests to check pull requests before deployment in CI/CD.
  - *Reason:* Evaluation incomplete (LLMError: LLM call to 'openai/gpt-6.2-astra' failed: litellm.RateLimitError: RateLimitError: OpenAIException - Your project has reached its configured enforced spend limit. Update your limit at https://platform.openai.com/settings/proj_OO6QJudCKJD2wLjbUL7hZ1Jc/limits.).
- **claim-4** ([1:14:24](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4464s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s)): Shepherd automatically creates a pull request for each module in a migration. When an engineer approves a root cause and requests a fix, Minion uses the available context to create a pull request.
  - *Reason:* Evaluation incomplete (LLMError: LLM call to 'openai/gpt-6.2-astra' failed: litellm.RateLimitError: RateLimitError: OpenAIException - Your project has reached its configured enforced spend limit. Update your limit at https://platform.openai.com/settings/proj_OO6QJudCKJD2wLjbUL7hZ1Jc/limits.).
- **claim-5** ([1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s), [1:30:07](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5407s)): The speaker estimates that testing and identifying the right APIs and properties used to take weeks and now takes on the order of days per policy. They suggest synthetic evaluations could speed deployment and verification, and say the proposed automated workflow needs guardrails and human verification steps.
  - *Reason:* Evaluation incomplete (LLMError: LLM call to 'openai/gpt-6.2-astra' failed: litellm.RateLimitError: RateLimitError: OpenAIException - Your project has reached its configured enforced spend limit. Update your limit at https://platform.openai.com/settings/proj_OO6QJudCKJD2wLjbUL7hZ1Jc/limits.).

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-03T14:39:15.543494+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `2.0`)
- **Supported Items:** 12/15 (partial=0, unsupported=3)
- **Valid Citations:** 21/27
