# Let's build GPT: from scratch, in code, spelled out.

**Channel:** Andrej Karpathy | **Source:** [YouTube](https://www.youtube.com/watch?v=kCc8FmEb1nY) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 52.0% | **Attribution Accuracy:** 4.2% | **Unsupported Assertions:** 6.7%

## Summary

Karpathy builds a character-level GPT from scratch on tiny Shakespeare. He starts with data handling and a bigram baseline, then derives self-attention through the causal averaging trick and adds multi-head attention, feed-forward layers, residuals, layer norm and dropout. The scaled-up decoder-only model reaches validation loss of about 1.48, and he compares it with nanoGPT and with ChatGPT's pre-training, fine-tuning and RLHF pipeline.

## Key Ideas

- **Character-level GPT on tiny Shakespeare**: Rather than reproduce production ChatGPT, the speaker builds a small character-level Transformer language model from scratch on the ~1MB tiny Shakespeare dataset, in the spirit of nanoGPT. ([03:10](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=190s), [06:55](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=415s))
- **Tokenization trade-off**: A 65-character vocabulary is encoded via lookup tables; subword tokenizers like SentencePiece and tiktoken give shorter sequences with larger codebooks, but the speaker chooses the simple character-level scheme. ([09:00](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=540s), [11:51](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=711s))
- **Chunked data with shifted targets**: After a 90/10 train/validation split, random block_size chunks are sampled with targets as inputs shifted by one, giving examples across all context lengths up to block_size. ([13:59](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=839s), [16:08](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=968s))
- **Batching independent sequences**: get_batch stacks random chunks into batch_size by block_size tensors (e.g. 4x8 giving 32 independent examples) so GPUs can process them in parallel. ([19:14](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1154s), [20:29](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1229s))
- **Bigram model, loss and generation**: The bigram model looks up each token's embedding row as logits, uses cross-entropy on reshaped logits, and generates by softmax-sampling the last time step with torch.multinomial. ([23:28](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1408s), [28:24](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1704s))
- **Script conversion and stable evaluation**: The notebook becomes a script with hyperparameters, CUDA device support, an averaged estimate-loss function, and eval/train modes with torch.no_grad. ([38:57](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2337s), [41:04](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2464s))
- **Causal averaging of past tokens**: Tokens must communicate with earlier positions only, with the simplest scheme being a lossy average over previous tokens, first implemented as a slow loop. ([43:42](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2622s), [45:15](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2715s))
- **Vectorizing with tril matmul and softmax masking**: A row-normalized torch.tril matrix via batched matmul reproduces the loop's averages, and the same matrix arises from masked_fill with negative infinity followed by softmax, a data-independent affinity that becomes data-dependent in self-attention. ([52:47](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3167s), [57:11](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3431s))
- **n_embed, LM head and positional embeddings**: The model gains an n_embed intermediate dimension, a linear lm_head to logits, and positional embeddings summed with token embeddings. ([58:46](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3526s), [1:01:39](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3699s))
- **Data-dependent attention via queries and keys**: Each token emits a query and a key, and their dot products yield data-dependent affinities of shape B×T×T instead of uniform averaging. ([1:03:18](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3798s), [1:03:52](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3832s))
- **Masking, softmax and values**: Affinities are triangular-masked so future tokens can't communicate, softmax-normalized, and used to aggregate a value projection v, where x is private and v is what a token communicates. ([1:08:43](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4123s), [1:10:22](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4222s))
- **Attention as communication with variants**: Attention is communication over directed graphs with no built-in notion of space, so positions need encodings; decoder blocks use the mask, encoder blocks don't, and cross-attention draws keys and values from an external source. ([1:12:34](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4354s), [1:14:32](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4472s))
- **Scaled attention, multi-head and feed-forward**: Scaling by 1/sqrt(head_size) keeps variance near one so softmax stays diffuse at initialization, and multi-head attention plus a per-token feed-forward layer lowered validation loss. ([1:17:12](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4632s), [1:23:41](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5021s))
- **Blocks, residuals, projection and layer norm**: Stacked blocks interleave communication and computation and rely on residual connections as a gradient superhighway; projections, a 4x wider feed-forward layer and layer norm bring validation loss to about 2.08. ([1:29:03](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5343s), [1:31:57](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5517s))
- **Decoder-only vs encoder-decoder**: The model is decoder-only with a triangular mask and no cross-attention because it only imitates unconditioned text, unlike the original translation Transformer whose encoder conditions the decoder. ([1:42:30](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6150s), [1:45:13](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6313s))
- **ChatGPT pipeline and scale gap**: ChatGPT roughly adds fine-tuning to a pre-trained document completer, using supervised Q&A data and then a reward model with PPO, and GPT-3 is architecturally near-identical to this model but vastly larger. *(hedged)* ([1:53:25](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6805s), [1:54:35](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6875s))

## Attributed Claims

- After setting up AdamW and a training loop, the bigram model's loss dropped from about 4.7 to roughly 2.5 over 10,000 iterations, still yielding non-Shakespearean text. *(hedged)* ([34:55](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2095s), [35:58](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2158s))
- The bigram model's observed initial loss was 4.87, higher than the expected ~4.17 for a uniform distribution over 65 characters. ([23:28](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1408s), [28:24](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1704s))
- Adding multi-head attention and a feed-forward layer lowered validation loss from about 2.4 to roughly 2.24. *(hedged)* ([1:17:12](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4632s), [1:23:41](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5021s))
- Pre-norm layer norms (applied per token over the 32 embedding dims) plus a final layer norm lowered validation loss slightly from 2.08 to 2.06. ([1:35:27](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5727s), [1:36:34](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5794s))
- With block size 256, embedding dimension 384, six heads, six layers and dropout 0.2, validation loss fell from about 2.07 to 1.48 in roughly 15 minutes on an A100, with Shakespeare-like but nonsensical output. *(hedged)* ([1:39:40](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5980s), [1:40:13](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6013s))
- nanoGPT's model.py is almost identical to the video's model, but batches all heads in one attention module and uses GELU to match OpenAI checkpoints. ([1:46:51](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6411s), [1:47:25](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6445s))
- nanoGPT's train.py adds checkpointing, learning-rate decay, compilation and distributed training. ([1:46:51](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6411s), [1:47:25](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6445s))
- GPT-3 is architecturally near-identical to the built model but roughly 10,000 to 1 million times larger. *(hedged)* ([1:53:25](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6805s), [1:54:35](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6875s))

---

## Provenance & Evaluation

- **Video ID:** `kCc8FmEb1nY`
- **Transcript SHA-256:** `fea8d1ebdd32ab3ff1d94632883bda5001dba6a2afca9a9298808f1053e44972`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T09:05:48.421471+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 13/25 (partial=12, unsupported=0)
- **Valid Citations:** 2/48
