# 20 AI Concepts Explained in 40 Minutes

**Channel:** Gaurav Sen | **Source:** [YouTube](https://www.youtube.com/watch?v=OYvlznJ4IZQ) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 66.7% | **Attribution Accuracy:** 45.5% | **Unsupported Assertions:** 0.0%

## Summary

The video walks through roughly 20 AI concepts, starting with LLM fundamentals such as tokens, vectors, attention, self-supervised training and transformers. It then covers adaptation and context techniques (fine-tuning, few-shot prompting, RAG, vector databases, MCP, context engineering, agents). It closes with reinforcement learning, chain of thought, reasoning models, small language models via distillation, and quantization.

## Key Ideas

- **Tokens, vectors, and attention**: LLMs split text into subword tokens and map them to vectors where similar meanings cluster. Attention combines ambiguous word vectors with context, so 'apple' shifts toward company or fruit. ([02:35](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=155s), [05:15](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=315s))
- **Self-supervised next-token training**: Models build next-token prediction tasks from raw text without human labels, penalizing wrong predictions via loss and weight updates. This makes training highly scalable. ([08:57](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=537s), [10:21](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=621s))
- **Transformer vs LLM**: A transformer, built from stacked attention and feedforward layers, is one architecture for building an LLM, like an engine in a car. It could be swapped for another architecture such as diffusion. *(hedged)* ([12:15](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=735s), [13:35](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=815s))
- **Fine-tuning, few-shot prompting, and RAG**: Fine-tuning specializes a base model on domain Q&A. Few-shot prompting and RAG add examples or retrieved documents to the query at inference, with RAG typically using a vector database and semantic similarity. ([14:52](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=892s), [18:32](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=1112s))
- **Context engineering, MCP, and agents**: Context engineering covers few-shot prompting, RAG, and MCP for external systems. It relies on summarization (sliding windows or cheap models) and underpins long-running agents. ([25:43](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=1543s), [28:06](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=1686s))
- **RLHF as hill climbing**: Reinforcement learning with human feedback assigns positive and negative scores to token paths, so the model optimizes toward outputs users like. ([31:28](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=1888s), [31:56](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=1916s))
- **Chain of thought and reasoning models**: Chain of thought works through step-by-step deductions before answering. Reasoning models solve problems stepwise but may instead use tree of thought, graph of thought, or tools. ([34:53](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2093s), [36:03](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2163s))
- **Small language models via distillation**: Company needs for control and data privacy drive small task-specific models, usually built by distillation. A student mimics a large teacher and its weights are adjusted when its output mismatches. ([38:06](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2286s), [40:51](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2451s))
- **Quantization for inference cost**: Quantization compresses model weights and is applied after training. It lowers production inference cost, not training cost. *(hedged)* ([41:29](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2489s), [42:11](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2531s))

## Attributed Claims

- Reinforcement learning only indicates which outcomes are more likely or beneficial, so it would predict heads after many heads, whereas a human who knows the coin is fair would say 50/50. The speaker presents this as a limit: RL lacks mental models. ([33:12](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=1992s), [34:12](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2052s))
- Quantizing weights from 32 to 8 bits gives roughly 75% memory savings. *(hedged)* ([41:29](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2489s), [42:11](https://www.youtube.com/watch?v=OYvlznJ4IZQ&t=2531s))

---

## Provenance & Evaluation

- **Video ID:** `OYvlznJ4IZQ`
- **Transcript SHA-256:** `c75b6d7f297e40995dd9935219ffbfec8a9a36bdc8f6318a9307ff6c1842c9af`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T08:32:43.961887+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 8/12 (partial=4, unsupported=0)
- **Valid Citations:** 10/22
