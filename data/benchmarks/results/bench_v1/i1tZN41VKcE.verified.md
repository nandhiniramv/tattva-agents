# Uber: Leading engineering through an agentic shift - The Pragmatic Summit

**Channel:** The Pragmatic Engineer | **Source:** [YouTube](https://www.youtube.com/watch?v=i1tZN41VKcE) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 81.8% | **Attribution Accuracy:** 71.4% | **Unsupported Assertions:** 1.8%

## Summary

Uber's developer platform leaders describe moving from AI-assisted coding to asynchronous background agents that take on toil such as upgrades, migrations and bug fixes, backed by internal infrastructure including Michelangelo, a central MCP gateway, AIFX CLI and Minion. They also cover code review tooling (code inbox smart assignment, a review grader) meant to reduce noise, then the obstacles: missing large-scale-change foundations that Google and Meta had, slower-than-expected adoption, activity metrics that are not business outcomes, and AI costs that have risen at least 6x since 2024.

## Key Ideas

- **Augment engineers by offloading toil**: Uber's CEO has stated that AI is one of the company's six strategic shifts, and the aim is to augment human productivity rather than automate all humans. Toil such as upgrades, migrations and bug fixes is pushed to AI, and 70% of the workflows developers pushed into the agentic system were toil tasks. `⚠️ Needs verification` ([02:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=148s), [06:43](https://www.youtube.com/watch?v=i1tZN41VKcE&t=403s))
- **Centralized agent infrastructure**: Uber built a central MCP gateway and registry for MCPs, enabled reusable, discoverable agents built through its Michelangelo platform, and built the AIFX CLI to provision, configure, and update agent clients with standard configuration. ([09:53](https://www.youtube.com/watch?v=i1tZN41VKcE&t=593s), [10:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=628s), [11:43](https://www.youtube.com/watch?v=i1tZN41VKcE&t=703s))
- **Managing review load with Code Inbox and comment filtering**: Uber's Code Inbox removes noise, surfaces only actionable items, and smart-assigns reviewers using ownership, compliance, history, time zone and calendar availability, with tracked SLOs. Its review flow also uses a review grader to keep only high-confidence comments and looks for duplicates across systems. `⚠️ Needs verification` ([19:34](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1174s), [22:29](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1349s))
- **Peer-shared wins beat top-down mandates**: Adoption was slower than the speaker expected, partly because developers are being asked to work in a way they are not used to. Top-down directives from leaders had some impact, but sharing wins between engineers was the more successful technique (adoption 'has erupted'), because engineers trust other engineers over directors. ([33:01](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1981s), [33:33](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2013s))
- **Model selection and cost management**: Uber matches models to tasks (a stronger model for planning, cheaper ones for execution in Minions), prefers infrastructure to choose models for developers, and keeps re-evaluating as new tools like JetBrains AI and Warp bring their own costing models. ([36:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2188s), [37:02](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2222s))

## Attributed Claims

- Synchronous tab completion and IDE chat gave roughly a 10-15% bump in overall dev velocity, which the speaker called pretty phenomenal but said didn't by itself drive the shift to peer programming. As model capability grew, this culminated in developers acting as their own tech leads directing asynchronously executing AI agents. *(hedged)* ([03:39](https://www.youtube.com/watch?v=i1tZN41VKcE&t=219s), [04:18](https://www.youtube.com/watch?v=i1tZN41VKcE&t=258s))
- Minion is Uber's formal background agent platform that runs on Uber's CI platform with its monorepos checked out and connects to MCP servers through AIFX. It is reachable through multiple entry points (web interface, Slack, GitHub PRs, CLI, APIs) and includes a prompt improver; in the speaker's demo, a user-reported error was fed into Minion and a Slack notification came 7 minutes later saying the task was done with a PR. `⚠️ Needs verification` ([14:32](https://www.youtube.com/watch?v=i1tZN41VKcE&t=872s), [17:02](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1022s))
- Uber's 10-15 years of historic infrastructure, including archaic code, makes connecting to AI hard, and even setting up MCP endpoints has been challenging. ([31:52](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1912s), [32:27](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1947s))
- The speaker says developer NPS, overall developer experience and self-reported developer satisfaction have never been higher, and that the amount of AI-landed code is amazing and engineering velocity is fantastic. But the CFO has asked about the impact on revenue, which the speaker says is not necessarily a solved problem for them. *(hedged)* ([34:08](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2048s), [35:22](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2122s))
- Uber's AI costs have risen at least 6x since 2024, moving from something the speaker could self-fund to something requiring CFO approval, partly because GPU and memory costs are high rather than necessarily because of Cursor or Anthropic. *(hedged)* ([35:53](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2153s), [36:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=2188s))

## ⚠️ Needs Verification

The following statements remained uncertain after bounded revision and should be checked against the linked video timestamps:

- **idea-1** ([02:28](https://www.youtube.com/watch?v=i1tZN41VKcE&t=148s), [06:43](https://www.youtube.com/watch?v=i1tZN41VKcE&t=403s)): Augment engineers by offloading toil: Uber's CEO has stated that AI is one of the company's six strategic shifts, and the aim is to augment human productivity rather than automate all humans. Toil such as upgrades, migrations and bug fixes is pushed to AI, and 70% of the workflows developers pushed into the agentic system were toil tasks.
  - *Reason:* The augmentation goal, the toil examples, and the 70% figure are supported by the cited E0/E1. The six-strategic-shifts claim appears only in retrieved E4/E3, which attribute it to 'Dara' without identifying him as CEO.
- **idea-3** ([19:34](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1174s), [22:29](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1349s)): Managing review load with Code Inbox and comment filtering: Uber's Code Inbox removes noise, surfaces only actionable items, and smart-assigns reviewers using ownership, compliance, history, time zone and calendar availability, with tracked SLOs. Its review flow also uses a review grader to keep only high-confidence comments and looks for duplicates across systems.
  - *Reason:* The Code Inbox details and the review-grader and deduplication details are each supported. However, the statement attributes the grader flow to Code Inbox ('Its review flow'), whereas the transcript describes it as part of a separate code-review bot pipeline.
- **claim-2** ([14:32](https://www.youtube.com/watch?v=i1tZN41VKcE&t=872s), [17:02](https://www.youtube.com/watch?v=i1tZN41VKcE&t=1022s)): Minion is Uber's formal background agent platform that runs on Uber's CI platform with its monorepos checked out and connects to MCP servers through AIFX. It is reachable through multiple entry points (web interface, Slack, GitHub PRs, CLI, APIs) and includes a prompt improver; in the speaker's demo, a user-reported error was fed into Minion and a Slack notification came 7 minutes later saying the task was done with a PR.
  - *Reason:* Every assertion is supported by the transcript. However, the 'formal background agent platform' label and the user-reported error demo are backed only by retrieved passages E2 and E3, not by the cited ones.

---

## Provenance & Evaluation

- **Video ID:** `i1tZN41VKcE`
- **Transcript SHA-256:** `c12a635f517c200a850e8e422a5652d3483e43f8d9801614d4b8d3b180d7f897`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T08:44:17.658158+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 9/11 (partial=2, unsupported=0)
- **Valid Citations:** 15/21
