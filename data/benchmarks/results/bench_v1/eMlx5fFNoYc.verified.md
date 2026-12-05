# Attention in transformers, step-by-step | Deep Learning Chapter 6

**Channel:** 3Blue1Brown | **Source:** [YouTube](https://www.youtube.com/watch?v=eMlx5fFNoYc) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

The video walks through how a single attention head in a transformer computes query, key, and value maps to update token embeddings with context. It then covers softmax and masking, parameter counts in GPT-3, cross-attention, multi-headed attention, and the stacking of many layers. It closes by arguing that attention works well largely because it parallelizes well on GPUs.

## Key Ideas

- **Attention adds context-dependent offsets**: A well-trained attention block computes what to add to a generic embedding to move it toward a more specific meaning, as a function of context (e.g., Eiffel tower vs. miniature Eiffel tower). ([02:33](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=153s), [03:06](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=186s))
- **Final vector must carry full context**: Since next-token prediction depends on the last vector in the sequence, attention must update it to encode all relevant context, as in the mystery novel example. ([03:39](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=219s), [04:11](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=251s))
- **Queries and keys**: Embeddings are mapped by W_Q into small query vectors and by a key matrix into the same small space, and keys match queries when they align (e.g., adjectives' keys with the query from 'creature'). ([06:14](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=374s), [07:19](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=439s), [07:51](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=471s))
- **Softmax creates the attention pattern**: Applying softmax down each column of key-query dot products gives weights between 0 and 1 that sum to 1, forming the attention pattern. ([09:29](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=569s), [10:03](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=603s))
- **Masking for efficient training**: Because training predicts the next token at every position, entries where later tokens influence earlier ones are set to negative infinity before softmax so they become zero. ([11:05](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=665s), [11:34](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=694s), [12:08](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=728s))
- **Value vectors update embeddings**: Value vectors produced by the value matrix are weighted by each column of the attention pattern and summed into a change delta-e that is added to the original embedding. ([14:07](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=847s), [14:39](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=879s))
- **Low-rank factored value map**: To keep the value map's parameter count equal to the key and query's, it is factored into value-down and value-up matrices, making it a low-rank transformation. ([16:54](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1014s), [17:27](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1047s), [17:55](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1075s))
- **Cross-attention**: Cross-attention is nearly identical to self-attention except that keys and queries act on different data sets (e.g., different languages), and it typically uses no masking. ([18:27](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1107s), [19:02](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1142s))
- **Many heads capture many kinds of context**: Different kinds of contextual updating would need different key, query, and value map parameters to capture different attention patterns. Running many distinct attention heads in parallel gives the model the capacity to learn many distinct ways that context changes meaning. ([19:59](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1199s), [21:41](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1301s))
- **Summing head outputs**: Each head proposes a change for every token position, and the proposed changes are summed across heads and added to the original embedding. ([21:08](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1268s), [21:41](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1301s))
- **Repeated layers refine embeddings**: Data passes through many attention blocks and multi-layer perceptrons, giving embeddings repeated chances to absorb increasingly nuanced context, with the hope that deeper layers encode abstract concepts like sentiment, tone, and genre. *(hedged)* ([23:16](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1396s), [23:43](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1423s))
- **Parallelizability drives attention's success**: The speaker says a big part of attention's success is that it is extremely parallelizable, letting a huge number of computations run quickly on GPUs. This matters, he says, because a big lesson of deep learning has been that scale alone seems to give huge qualitative improvements in model performance. *(hedged)* ([24:50](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1490s))

## Attributed Claims

- The initial token embedding is effectively a lookup table with no reference to context, so a word like 'mole' gets the same vector in every phrase until later steps pass in surrounding information. ([02:04](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=124s))
- Dot products between every key-query pair form a grid of relevance scores ranging from negative to positive infinity, where large values mean a word attends to another. ([08:22](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=502s), [08:59](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=539s))
- The transformer paper divides the key-query dot products by the square root of the key-query dimension for numerical stability, then applies softmax column by column. ([10:03](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=603s), [10:35](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=635s))
- The attention pattern's size equals the square of the context size, making context length a major bottleneck for large language models. ([12:34](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=754s))
- In GPT-3, the key and query matrices each have 12,288 columns and 128 rows, giving roughly 1.5 million parameters each, whereas a full square value matrix would need about 150 million. *(hedged)* ([15:44](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=944s), [16:20](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=980s))
- GPT-3 uses 96 heads per multi-headed attention block, producing 96 distinct attention patterns. ([20:31](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1231s))
- Each multi-headed attention block has around 600 million parameters, and in practice the per-head value-up matrices are combined into one output matrix, so a head's 'value matrix' usually means only the value-down projection. *(hedged)* ([21:41](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1301s), [22:45](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1365s))
- GPT-3 has 96 layers, so its attention key, query, and value parameters total just under 58 billion, about a third of its 175 billion total parameters. ([23:43](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1423s), [24:21](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1461s))

---

## Provenance & Evaluation

- **Video ID:** `eMlx5fFNoYc`
- **Transcript SHA-256:** `6fc81569f9b9e064b6b4fd88ecb86f5c3f1c872bc6cf2d4f28cdc22e1ed4420e`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T08:38:03.298540+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 21/21 (partial=0, unsupported=0)
- **Valid Citations:** 39/39
