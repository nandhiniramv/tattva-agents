# Uber: Leading engineering through an agentic shift - The Pragmatic Summit

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=i1tZN41VKcE) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 54.5% | **Attribution Accuracy:** 40.0% | **Unsupported Assertions:** 3.8%

## Summary

Uber's developer platform leaders describe moving from AI-assisted coding to asynchronous background agents that absorb toil, backed by internal infrastructure such as Michelangelo, an MCP gateway, AIFX and Minion. They cover the tooling built to handle the load agents create, then the obstacles: legacy infrastructure, slower-than-expected adoption, activity metrics that don't show business impact, and rapidly rising AI costs.

## Key Ideas

- **Augment engineers by offloading toil**: Uber treats AI as a strategic shift to augment rather than replace engineers, pushing toil like migrations, upgrades and bug fixes to agents; 70% of submitted agentic workflows were toil tasks. ([02:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=148s), [06:43](https://www.youtube.com/watch?v=i1tZN41VKcE&t=403s))
- **Centralized agent infrastructure**: Uber built on Michelangelo with a central MCP gateway and registry, reusable agents, and the AIFX CLI to provision and configure agent clients consistently. ([09:53](https://www.youtube.com/watch?v=i1tZN41VKcE&t=593s), [10:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=628s))
- **Managing review, testing and migration load**: As agents generate more code, Uber uses Code Inbox, uReview with grading and dedup, Auto Cover with a critic validator, and the Shepherd campaign platform to keep review, test quality and large-scale migrations manageable. ([19:34](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1174s), [22:29](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1349s))
- **Peer-shared wins beat top-down mandates**: Adoption was slower than expected because developers must work in an unfamiliar way; top-down directives helped somewhat, but engineers sharing wins with each other drove far more adoption because they trust peers over directors. ([33:01](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1981s), [33:33](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2013s))
- **Model selection and cost management**: Uber matches models to tasks (a stronger model for planning, cheaper ones for execution in Minions), prefers infrastructure to choose models for developers, and keeps re-evaluating as new tools like JetBrains AI and Warp bring their own costing models. ([36:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2188s), [37:02](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2222s))

## Attributed Claims

- Synchronous tab completion and IDE chat gave only roughly a 10-15% velocity bump, whereas growing model capability let developers act as their own tech leads directing asynchronous agents. *(hedged)* ([03:39](https://www.youtube.com/watch?v=i1tZN41VKcE&t=219s), [04:18](https://www.youtube.com/watch?v=i1tZN41VKcE&t=258s))
- Minion is Uber's in-house background agent platform running on its own CI infrastructure with monorepos, MCP access via AIFX, multiple entry points, and a prompt improver, enabling parallel agents (demo: bug report to PR in about 7 minutes). ([13:57](https://www.youtube.com/watch?v=i1tZN41VKcE&t=837s), [15:07](https://www.youtube.com/watch?v=i1tZN41VKcE&t=907s))
- Uber's 10-15 years of historic infrastructure, including archaic code, makes connecting to AI hard, and even setting up MCP endpoints has been challenging. ([31:52](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1912s), [32:27](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1947s))
- Developer satisfaction, velocity and AI-landed code are at record highs, but these are activity metrics; the CFO wants revenue impact, which remains unsolved. ([34:08](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2048s), [35:22](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2122s))
- Uber's AI costs have risen at least 6x since 2024, moving from something the speaker could self-fund to something requiring CFO approval, partly because GPU and memory costs are high rather than necessarily because of Cursor or Anthropic. *(hedged)* ([35:53](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2153s), [36:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2188s))

---

## Provenance & Evaluation

- **Video ID:** `i1tZN41VKcE`
- **Transcript SHA-256:** `c12a635f517c200a850e8e422a5652d3483e43f8d9801614d4b8d3b180d7f897`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T08:44:17.658158+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 6/11 (partial=5, unsupported=0)
- **Valid Citations:** 8/20
