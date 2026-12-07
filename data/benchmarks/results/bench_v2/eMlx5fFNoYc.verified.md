# Attention in transformers, step-by-step | Deep Learning Chapter 6

**Channel:** 3Blue1Brown | **Source:** [YouTube](https://www.youtube.com/watch?v=eMlx5fFNoYc) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

The video walks through how a single attention head in a transformer works, using an adjective-noun example. It covers queries, keys, the softmax attention pattern, masking, and value maps. It then extends this to cross-attention, multi-headed attention, and GPT-3 parameter counts, and explains how stacked attention and MLP blocks refine embeddings, with parallelizability behind attention's success.

## Key Ideas

- **Directions in embedding space carry meaning**: Directions in the high-dimensional embedding space can correspond to semantic meaning, such as moving from a masculine noun to the corresponding feminine noun. ([00:30](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=30s), [00:57](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=57s))
- **Attention refines generic embeddings using context**: A well-trained attention block computes what to add to a generic embedding to move it toward a specific meaning, as in refining "tower" toward "Eiffel tower" and further with "miniature". *(hedged)* ([02:33](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=153s), [03:06](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=186s))
- **Queries and keys from learned matrices**: Embeddings are multiplied by a query matrix and a key matrix into a much smaller space (say 128 dimensions), and a key matches a query when the two vectors closely align. *(hedged)* ([06:14](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=374s), [07:19](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=439s), [07:51](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=471s))
- **Softmax produces the attention pattern**: Softmax along each column turns the key-query scores into values between 0 and 1 that sum to 1, giving weights for how relevant each word is; this grid is called an attention pattern. ([09:29](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=569s), [10:03](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=603s))
- **Masking prevents later tokens influencing earlier ones**: Because training predicts the next token at every position, later tokens must not influence earlier ones, so those entries are set to negative infinity before softmax, which turns them into zero while keeping columns normalized. ([11:05](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=665s), [11:34](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=694s), [12:08](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=728s))
- **Value vectors and weighted sum update embeddings**: The value matrix produces value vectors saying what to add to another word's embedding; these are scaled by attention weights and summed into delta-e, which is added to the original embedding. ([14:07](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=847s), [14:39](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=879s), [15:13](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=913s))
- **Value map factored as low rank**: Instead of one square value matrix, the value map is factored into value down and value up matrices, constraining it to a low-rank transformation with the same parameter count as the key and query. ([16:20](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=980s), [16:54](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1014s), [17:27](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1047s), [17:55](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1075s))
- **Cross-attention**: Cross-attention is nearly identical to self-attention except the key and query maps act on different data sets (e.g., two languages), and it typically has no masking. ([18:27](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1107s), [19:02](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1142s))
- **Multi-headed attention**: Each head, with its own key, query and value parameters, proposes a change to each token's embedding, and these changes are summed and added to the original embedding. In principle, different heads could capture different types of contextual updates, though in practice the true behavior of these maps is much more difficult to interpret. *(hedged)* ([20:31](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1231s), [21:08](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1268s), [19:59](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1199s))
- **Repeated attention and MLP blocks refine embeddings**: Data passes through many copies of attention blocks and multi-layer perceptrons, giving each embedding repeated chances to be influenced by more nuanced surroundings. ([23:16](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1396s))
- **Deeper layers may encode abstract ideas**: The hope is that deeper in the network, embeddings capture higher-level ideas such as sentiment, tone, whether something is a poem, and relevant scientific truths. *(hedged)* ([23:43](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1423s))
- **Parallelizability drives attention's success**: Attention's success owes much to being extremely parallelizable on GPUs, which matters because scale alone has seemed to give large qualitative improvements in deep learning. ([24:50](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1490s))

## Attributed Claims

- The initial token embedding is effectively a lookup table with no reference to context, so a word like "mole" gets the same vector in every phrase until later steps pass in information from surrounding embeddings. ([02:04](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=124s))
- Next-token prediction depends entirely on the last vector in the sequence, so for the model to predict accurately, attention blocks must update it to encode all relevant information from the context window. ([03:39](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=219s), [04:11](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=251s))
- The original transformer paper writes attention compactly, dividing the query-key dot product grid by the square root of the key-query space dimension for numerical stability, then applying softmax column by column. ([10:03](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=603s), [10:35](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=635s))
- The attention pattern's size equals the square of the context size, making context size a major bottleneck for large language models and making scaling it up non-trivial. ([12:34](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=754s))
- In GPT-3, the key and query matrices each have 12,288 columns and 128 rows, giving about 1.5 million parameters each. ([15:44](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=944s))
- All four matrices have the same size, so one attention head has about 6.3 million parameters. ([17:55](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1075s))
- GPT-3 uses 96 attention heads per block, and each multi-headed attention block has around 600 million parameters. *(hedged)* ([20:31](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1231s), [21:41](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1301s))
- GPT-3 has 96 layers, giving just under 58 billion attention parameters, which is only about a third of its 175 billion total. ([23:43](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1423s), [24:21](https://www.youtube.com/watch?v=eMlx5fFNoYc&t=1461s))

---

## Provenance & Evaluation

- **Video ID:** `eMlx5fFNoYc`
- **Transcript SHA-256:** `6fc81569f9b9e064b6b4fd88ecb86f5c3f1c872bc6cf2d4f28cdc22e1ed4420e`
- **Prompt Version:** `2.3`
- **Generated At:** `2026-12-07T08:11:25.425600+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 21/21 (partial=0, unsupported=0)
- **Valid Citations:** 39/39
