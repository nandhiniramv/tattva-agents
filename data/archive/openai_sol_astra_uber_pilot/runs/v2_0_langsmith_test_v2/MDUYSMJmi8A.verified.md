# Uber’s AI infra, from the inside

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=MDUYSMJmi8A) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `openai/gpt-6.2-sol`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Claims:** 0.0%

## Summary

Uber’s investments in shared service and developer platforms laid the groundwork for its AI infrastructure, which centralizes model access, policy checks, and tool discovery. Coding agents use shared workspaces and company context to turn plans and bug reports into pull requests, with automated checks and mandatory human review before merge. The video also looks at agent-assisted support policy work and explains why Uber measures end-to-end feature delivery rather than code volume alone.

## Key Ideas

- **Service infrastructure at scale**: As Uber grew from about two services to thousands, it built internal infrastructure to help teams build, deploy, and monitor services. *(hedged)* ([06:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=360s), [06:30](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=390s))
- **Cloud workspaces for agents**: The team built on cloud development pods that could have tools installed and, in the Java example, had the build system cached. They created a pod with all repositories so agents could inspect context and open pull requests across repositories. *(hedged)* ([17:13](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1033s), [17:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1061s))
- **Centralized model access**: Uber routes model traffic through one gateway and applies shared policies to requests and responses. ([22:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1363s), [23:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1394s))
- **Common tool gateway**: Uber exposes internal and vendor tools through a shared MCP gateway, using registered service interfaces to generate default tool specs. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s), [31:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1905s))
- **Skill discovery and context**: Uber auto-installs a shared skill marketplace and uses a context graph to identify relevant domains and services before its assistant reads documents. ([38:09](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2289s), [40:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2412s))
- **Engineering assets and design tracking**: Uber’s context graph links employees to the engineering assets they manage and tracks who works on design documents, their approval status, and their links to Jira or Linear. ([41:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2471s), [48:42](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=2922s))
- **Background coding with Minion**: Minion V2 can execute a plan or a simple prompt in the background and generate pull requests across repositories. At the time, around 15% of production pull requests went through Minion overall. *(hedged)* ([50:38](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3038s), [51:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3074s))
- **Automated checks, human decisions**: Agents can run checks before opening pull requests, and automated flags help focus reviewer attention without replacing human merge decisions. ([56:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3371s), [1:32:53](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5573s))
- **Staging and traffic replay**: Uber tests branch deployments with designated accounts and uses combinations derived from live requests for pre-deployment checks. ([1:00:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3641s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s))
- **From bug reports to fixes**: Debugger Assist proposes root causes from telemetry and code for engineer review, after which Minion drafts a fix and links the pull request to Jira. ([1:19:12](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4752s), [1:19:44](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4784s))
- **Measure feature delivery**: Uber tags pull requests by complexity and work type. It aims to reduce median feature delivery time and can look for bottlenecks in the PRD, launch, and rollout phases. *(hedged)* ([1:24:04](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5044s), [1:25:45](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5145s))
- **Manage parallel agent work**: Engineers give agents clear context, specifications, and constraints, then track parallel sessions and check the generated code. ([1:27:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5231s), [1:27:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5261s))
- **Agents draft support policies**: Agents create an initial support policy draft, and the workflow automates configuration setup and manual testing. The speaker estimates that the work used to take weeks and now takes on the order of days per policy. *(hedged)* ([1:29:09](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5349s), [1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))
- **Mature platforms may ease adoption**: Uber’s reuse of nearly all its 2017 Dev Pods infrastructure for Minions illustrates why the host suggests mature developer platforms may ease agent adoption. *(hedged)* ([1:33:21](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5601s), [1:33:51](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5631s))

## Attributed Claims

- Uber’s Model Gateway offers OpenAI- or Anthropic-compatible API access. AI Guard can enforce policies consistently across projects to help prevent sensitive content from reaching users. *(hedged)* ([22:43](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1363s), [23:14](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1394s))
- Uber generates default MCP specs from registered Thrift and Protobuf interfaces. ([30:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=1836s))
- One command runs lint, coverage, build, and template checks before a pull request, and an engineer must review every change before merge. ([56:11](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3371s), [59:10](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3550s))
- Slate routes designated test accounts to branch deployments, while Match Guard derives request combinations from live traffic for pre-deployment checks. ([1:00:41](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=3641s), [1:08:00](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=4080s))
- Synthetic evaluations can speed up policy verification. *(hedged)* ([1:29:36](https://www.youtube.com/watch?v=MDUYSMJmi8A&t=5376s))

---

## Provenance & Evaluation

- **Video ID:** `MDUYSMJmi8A`
- **Transcript SHA-256:** `f6e14beed96800932f340bb3aebe87e855fd7efa337d1da84912018f192f3a5b`
- **Prompt Version:** `2.0`
- **Generated At:** `2026-12-03T11:08:15.324218+00:00`
- **Judge Model:** `openai/gpt-6.2-astra` (prompt `1.0`)
- **Supported Items:** 19/19 (partial=0, unsupported=0)
- **Valid Citations:** 36/36
