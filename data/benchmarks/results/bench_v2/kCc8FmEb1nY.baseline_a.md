# Let's build GPT: from scratch, in code, spelled out.

**Channel:** Andrej Karpathy | **Source:** [YouTube](https://www.youtube.com/watch?v=kCc8FmEb1nY) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 41.7% | **Attribution Accuracy:** 14.6% | **Unsupported Assertions:** 7.6%

## Summary

The video builds a small character-level, decoder-only Transformer on tiny Shakespeare. It starts from a bigram baseline, then develops causal averaging, self-attention, multi-head attention, residual connections, layer norm and dropout, and scales the model up to lower validation loss. It ends by comparing the model with the encoder-decoder design, nanoGPT, and ChatGPT's pre-training and alignment stages.

## Key Ideas

- **ChatGPT as probabilistic language model**: ChatGPT generates words sequentially and can give different answers to the same prompt, and as a language model it completes sequences using the Transformer architecture from "Attention is All You Need". ([00:00](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=0s), [02:02](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=122s))
- **Plan: character-level Transformer on tiny Shakespeare**: Rather than reproduce ChatGPT, the speaker trains a character-level Transformer on the roughly 1 MB tiny Shakespeare file to predict the next character, in contrast to ChatGPT's subword tokens. ([03:10](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=190s), [05:19](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=319s))
- **Character vocabulary and tokenization**: The sorted set of unique characters gives a 65-character vocabulary, and lookup tables encode and decode text to integers, chosen over subword tokenizers despite longer sequences. ([09:00](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=540s), [09:35](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=575s))
- **Train/validation split and batching**: Data is split 90% train and 10% validation, and training samples random chunks up to block size, each holding block_size examples, stacked into batches processed independently and in parallel. ([13:32](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=812s), [15:31](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=931s))
- **Bigram model, loss and generation**: The bigram model uses an embedding table to produce logits, reshaped for cross entropy, with an initial loss of 4.87 versus the expected 4.17. Generation samples one token at a time via softmax and multinomial. ([22:53](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1373s), [28:24](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1704s))
- **Untrained generation and AdamW training loop**: Generation from the untrained bigram model starts from a 1x1 zero tensor and produces garbage because the model is random, so he trains it with AdamW at batch size 32 in a standard sample, loss, zero-grad, backprop, update loop. *(hedged)* ([32:11](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=1931s), [34:55](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2095s))
- **Script practices: GPU, averaged loss, eval mode, no_grad**: The script adds CUDA support by moving data, model, and context to the device, and an estimate-loss function that averages over multiple batches for less noisy train and validation loss. It also uses eval/train mode switching and torch.no_grad for memory efficiency. ([39:26](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2366s), [41:04](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2464s))
- **Causal averaging via lower-triangular matrix multiply**: Tokens should receive information only from earlier positions, which a loop (bag of words) does by averaging preceding tokens. A lower-triangular matrix of ones, normalized so rows sum to one, does this much more efficiently in a batched matrix multiply that matches the loop result. ([49:17](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2957s), [53:28](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3208s))
- **Masked softmax and positional embeddings**: Filling the upper triangle with negative infinity and applying softmax gives the same averaging matrix, whose zeros can become data-dependent affinities in self-attention. The model also gains n_embed token embeddings, an lm_head, and positional embeddings added by broadcasting. ([55:23](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3323s), [1:01:06](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3666s))
- **Data-dependent attention via queries and keys**: Because uniform averaging ignores that tokens find different other tokens interesting, each token emits a query and a key whose dot products give data-dependent affinities, yielding a B×T×T affinity matrix that differs per batch element. *(hedged)* ([1:03:18](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3798s), [1:03:52](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=3832s))
- **Masking, softmax and value aggregation**: Affinities are masked with a triangular mask so future tokens cannot communicate, passed through softmax into weights summing to one, and used to aggregate value vectors V (what a token communicates) rather than the private X. ([1:08:43](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4123s), [1:10:22](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4222s))
- **Attention as general communication with variants**: Attention is a communication mechanism over directed graphs with no built-in notion of space, and batch elements never communicate. Decoder blocks use the triangular mask while encoder blocks do not, and cross-attention takes keys and values from a separate source. ([1:12:34](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4354s), [1:15:33](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4533s))
- **Multi-head attention, feed-forward, and residual connections**: Multi-head attention concatenates parallel heads (four 8-dimensional heads giving 32), and a feed-forward layer adds per-token computation. Stacked blocks needed residual connections, which act as a gradient superhighway, to optimize well. ([1:22:28](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4948s), [1:28:27](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5307s))
- **Projection and wider feed-forward layer**: A linear projection maps the concatenated attention heads back into the residual pathway, and the feed-forward inner layer is made four times the embedding size and projected back down, which lowers validation loss to 2.08. ([1:30:49](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5449s), [1:31:57](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5517s))
- **Pre-norm layer norm acting per token**: Layer norm normalizes each example's row (per token) and needs no running buffers or train/test distinction. Applied before self-attention and feed-forward, it lowers validation loss slightly from 2.08 to 2.06. ([1:34:10](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5650s), [1:35:27](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5727s))
- **Decoder-only vs encoder-decoder, nanoGPT, and ChatGPT stages**: The video's model is decoder-only because it generates unconditioned text, whereas the original encoder-decoder design conditions on an encoded French sentence via cross attention. After pre-training, ChatGPT is fine-tuned on question-answer documents and aligned with a reward model and PPO, while nanoGPT and the video cover only pre-training. *(hedged)* ([1:45:47](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6347s), [1:53:25](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6805s))

## Attributed Claims

- Training reduced the bigram loss from about 4.7 to about 2.5 after 10,000 iterations, but the output is still poor because predictions use only the last character. ([35:58](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2158s), [36:50](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2210s))
- The bigram model's tokens need to interact, which is what kicks off the Transformer. ([37:25](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=2245s))
- With unit-variance keys and queries, raw scores have variance on the order of head size. Scaling by one over the square root of head size restores variance of one and keeps softmax diffuse at initialization instead of near one-hot. ([1:17:12](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4632s), [1:17:40](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=4660s))
- Dropout was added as a regularizer before scaling up the model. *(hedged)* ([1:39:16](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=5956s))
- The larger model (block size 256, embedding dimension 384, six heads, six layers, dropout 0.2) lowered validation loss from about 2.07 to 1.48 in roughly 15 minutes on an A100 GPU. *(hedged)* ([1:40:13](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6013s))
- nanoGPT's model.py is nearly identical to the video's model except for batched heads and GELU. ([1:47:59](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6479s))
- ChatGPT's pre-training stage yields a document completer, which is then fine-tuned on question-answer documents. *(hedged)* ([1:51:52](https://www.youtube.com/watch?v=kCc8FmEb1nY&t=6712s))

---

## Provenance & Evaluation

- **Video ID:** `kCc8FmEb1nY`
- **Transcript SHA-256:** `fea8d1ebdd32ab3ff1d94632883bda5001dba6a2afca9a9298808f1053e44972`
- **Prompt Version:** `2.3`
- **Generated At:** `2026-12-07T08:32:20.163741+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 10/24 (partial=14, unsupported=0)
- **Valid Citations:** 6/41
