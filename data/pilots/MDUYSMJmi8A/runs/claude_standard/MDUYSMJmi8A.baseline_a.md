# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 42.9% | **Attribution Accuracy:** 38.9% | **Unsupported Claims:** 0.0%

## Summary

The Pragmatic Engineer interviews Uber about how its long-running developer platform investments underpin its AI infrastructure. Dev pods, a unified Model Gateway, an MCP Gateway, a skills monorepo, a context graph and the Minion background agent were built on existing systems. Testing environments (Slate, Capri) and migration and bug-fix pipelines support agents, while humans still review every PR.

## Key Ideas

- **Hyper-growth drove custom infrastructure**: Uber's growth from two services to thousands of microservices, at a scale with few off-the-shelf options, led it to build its own tooling like M3DB, Michelangelo and Cadence, several later open sourced. ([06:30](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=390s), [09:46](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=586s))
- **Dev pods extended for AI agents**: Cloud dev pods tied to per-language mono repos were extended into a mega pod with all repositories and preinstalled tools like Claude Code, Codex and OpenCode so agents can make cross-repo PRs. ([17:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1061s), [18:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1094s))
- **Unified Model Gateway**: A single OpenAI- or Anthropic-compatible gateway built on Michelangelo GenAI fronts all open and closed vendor models, keeping Uber agnostic to fast-changing models and harnesses. ([19:40](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1180s), [22:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1363s))
- **MCP Gateway with config-only enablement**: The MCP Gateway generates LLM-optimized API descriptions, lets teams enable MCPs via config and security policy changes alone, serves internal and vendor tools the same way, and projects MCPs as CLIs. ([31:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1905s), [32:19](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1939s))
- **Central cross-harness skills monorepo**: A skills monorepo with portable plugins, skills and quality gates lets Uber update skills in one place, move them to the token-efficient CLI pattern, and auto-install the marketplace for everyone. ([34:27](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2067s), [37:33](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2253s))
- **Context graph as default grounding**: A graph linking people and assets such as PRs, design docs, tables and queries is navigated by agents first, cutting turns and often improving quality, cost and latency, and also powers the permission-preserving Cortana assistant. ([40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s), [41:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2471s))
- **Standardized validation and post-PR workflow**: Humans and agents share one build/test path, CI checks are shifted left behind a single validate command, and self-healing CI and a code inbox ease review bottlenecks as PR volume grows. ([54:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3285s), [56:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3371s))
- **Slate end-to-end environments for agents**: Slate deploys a branch to its own instance and routes a pinned test account's traffic to it via Jaeger baggage and service-mesh routing, and agents deploy Slate through MCP to run A/B comparisons and produce before/after PR reports. ([1:01:17](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3677s), [1:05:29](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3929s))
- **Capri capture/replay and match guard**: Production traffic is captured with request, response and downstream-call metadata, so rule-derived combinations can be validated pre-deploy in CI/CD, replayed on Slate, and used by agents in fix-and-verify loops. ([1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s), [1:11:52](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4312s))
- **Capri simplifies capture and replay**: Capri makes capturing and replaying sessions far easier than the earlier tools Deputy and Cerebro, helping reproduce bugs and verify fixes. ([1:31:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5513s), [1:32:22](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5542s))
- **Cautious human review with possible auto-landing**: Because incidents are costly, an engineer still reviews every PR, though Uber might auto-land some low-risk PRs once risk scoring and AI review earn enough confidence. *(hedged)* ([59:10](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3550s), [59:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3582s))
- **Code review shifting to AI-assisted triage**: With Code Inbox, humans still approve every PR, but automated and AI checks signal risk and quality so engineers decide which PRs need in-depth review and which are safe for an LGTM. ([1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- **Automated migrations, code improvement and bug-fix pipelines**: Shepherd campaigns generate per-module migration PRs (now agentic), Fox opts services into weekly agent-skill PRs, and employee bug reports flow through Debugger Assist to Minion PRs with replayable network responses. ([1:14:58](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4498s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- **Shift to context engineering and feature velocity**: With a capability overhang in models, Uber measures feature velocity rather than raw code throughput, and engineering work shifts toward context engineering, multitasking, fast verification and setting up agents to build and verify. ([1:22:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4934s), [1:28:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5292s))
- **Platform teams predict AI benefit**: The host observes that companies gaining the most from AI seem to be those that had developer platform teams before AI, at least in Uber's case. *(hedged)* ([1:33:51](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5631s))

## Attributed Claims

- Because all model requests pass through the gateway, Uber runs AI Guard security models on each request and response, tracks attribution, audit and billing, and uses spend tiers with simple manager approval plus a cost check plugin. ([23:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1394s), [26:47](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1607s))
- Starting around April 2025, Uber built an MCP Gateway as the single gateway for all tools, auto-generating MCP servers and tools from the central Thrift and Protobuf IDL registry for any service. ([30:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1800s), [30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s))
- Around 15% of Uber's production PRs go through Minion V2, which works cross-repo from web or Slack and runs on pre-warmed dev pods that spin up in seconds. *(hedged)* ([50:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3038s), [53:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3223s))
- Ten years ago Uber had about 5,000 services with about 2,000 engineers; today it has roughly 4,500 to 5,000 services that are better sized rather than more micro. *(hedged)* ([1:31:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5513s))
- Uber reused almost all of its 2017 cloud development environment (Dev Pods) infrastructure to build its Minions cloud agents, and agents can use existing validation and rollout systems as tools or feedback loops. ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.1`
- **Generated At:** `2026-12-04T04:57:06.015861+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.0`)
- **Supported Items:** 9/21 (partial=12, unsupported=0)
- **Valid Citations:** 14/36
