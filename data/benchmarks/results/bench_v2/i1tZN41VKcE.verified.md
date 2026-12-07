# Uber: Leading engineering through an agentic shift - The Pragmatic Summit

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=i1tZN41VKcE) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

Uber's developer platform leaders describe an agentic shift intended to augment engineers by offloading toil, supported by infrastructure such as MCP deployment and an MCP registry, specialized agents, the AIFX CLI, Minion, review tooling and Shepherd-based migrations. They also discuss people-side challenges like slow adoption, where peer sharing worked better than mandates, alongside reported positive developer metrics and the need to manage rising AI costs.

## Key Ideas

- **Augment humans, offload toil to agents**: Uber wants generative AI to augment rather than replace people, and pushing toil like upgrades, migrations and bug fixes to agents is meant to let engineers focus on creative work rather than toil. ([02:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=148s))
- **Minion background agent platform**: Minion is built on Uber's own infrastructure and CI platform, reachable via web, Slack, GitHub PRs, CLI and APIs, with monorepos pre-checked out and a prompt improver to raise success rates. ([13:57](https://www.youtube.com/watch?v=i1tZN41VKcE&t=837s), [14:32](https://www.youtube.com/watch?v=i1tZN41VKcE&t=872s), [16:34](https://www.youtube.com/watch?v=i1tZN41VKcE&t=994s), [17:02](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1022s))
- **Handling review load from more generated code**: Code Inbox and U Review reduce review overhead through noise-reduced PR inboxes, reviewer assignment with SLOs, risk analysis, and a filtered, graded review pipeline. ([19:04](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1144s), [19:34](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1174s), [21:07](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1267s), [22:29](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1349s))
- **Large-scale migrations and adaptability**: Auto Migrate and the Shepherd campaign platform automate migrations via YAML-defined prompts or scripts, and abstraction layers let Uber swap models or technology as the AI landscape changes. ([28:05](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1685s), [30:44](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1844s))
- **Peer sharing beats mandates**: Top-down directives had some impact, but sharing wins between engineers made adoption erupt because engineers trust other engineers more than directors. ([33:01](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1981s), [33:33](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2013s))
- **Matching models to tasks**: Uber is helping developers choose the right model per job, wants infrastructure to make this choice automatically, and must keep re-evaluating as new tools with their own costing models arrive. ([36:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2188s), [37:02](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2222s))

## Attributed Claims

- 70% of the workflows developers pushed into Uber's agentic system after it was made available were toil tasks. ([06:43](https://www.youtube.com/watch?v=i1tZN41VKcE&t=403s))
- Uber built a central MCP gateway with a registry and sandbox, and the AIFX CLI to provision and configure agent clients consistently. ([09:53](https://www.youtube.com/watch?v=i1tZN41VKcE&t=593s), [11:43](https://www.youtube.com/watch?v=i1tZN41VKcE&t=703s))
- Uber's mix of sophisticated and archaic code built over 10 to 15 years made AI integration hard, including setting up MCP endpoints, and adoption has been slower than the speaker expected despite a demo in which four VPs landed code within 24 minutes. ([31:52](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1912s), [32:27](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1947s))
- Developer experience and developer satisfaction metrics have never been higher and engineering velocity is fantastic, but these are activity metrics, and measuring revenue impact, which the CFO wants, is not necessarily a solved problem for Uber. *(hedged)* ([34:08](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2048s), [35:22](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2122s), [34:47](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2087s))
- Since 2024 Uber's AI costs have risen at least 6x, moving the spend from something the speaker could self-fund to something needing CFO approval; the speaker attributes this to high GPU and memory costs rather than necessarily to Cursor or Anthropic. *(hedged)* ([35:53](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2153s), [36:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2188s))

---

## Provenance & Evaluation

- **Video ID:** `i1tZN41VKcE`
- **Transcript SHA-256:** `c12a635f517c200a850e8e422a5652d3483e43f8d9801614d4b8d3b180d7f897`
- **Prompt Version:** `2.3`
- **Generated At:** `2026-12-07T08:17:46.019517+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 12/12 (partial=0, unsupported=0)
- **Valid Citations:** 25/25
