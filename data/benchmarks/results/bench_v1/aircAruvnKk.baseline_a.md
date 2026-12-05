# But what is a neural network? | Deep learning chapter 1

**Channel:** 3Blue1Brown | **Source:** [YouTube](https://www.youtube.com/watch?v=aircAruvnKk) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `FLAGGED` | **Groundedness:** 93.3% | **Attribution Accuracy:** 68.0% | **Unsupported Assertions:** 0.0%

## Summary

The video introduces a plain neural network for recognizing handwritten digits from 28x28 pixel images, explaining neurons as activations, the layered structure, and the hope that layers build up from edges to patterns to digits. It shows how weights, biases, and the sigmoid compute each neuron's activation, then compacts this into matrix-vector notation. The network is framed as one function with about 13,000 parameters that learning must set, with a closing note that ReLU has largely replaced sigmoid.

## Key Ideas

- **Easy for brains, hard to program**: Brains recognize varied 3s effortlessly despite very different pixel values, but writing a program to map a 28x28 pixel grid to a digit is dauntingly difficult. ([00:04](https://www.youtube.com/watch?v=aircAruvnKk&t=4s), [00:28](https://www.youtube.com/watch?v=aircAruvnKk&t=28s))
- **Structure first, learning later**: This video presents the structure of a plain vanilla neural network as math, with how it learns deferred to the next video. ([01:07](https://www.youtube.com/watch?v=aircAruvnKk&t=67s), [02:05](https://www.youtube.com/watch?v=aircAruvnKk&t=125s))
- **Layers as hierarchical abstraction**: The hope is that late-layer neurons detect subcomponents like loops and lines, which are in turn built from edges detected in early layers, so the final layer only learns which combinations form which digits. *(hedged)* ([05:22](https://www.youtube.com/watch?v=aircAruvnKk&t=322s), [06:32](https://www.youtube.com/watch?v=aircAruvnKk&t=392s))
- **Weighted sums select pixel patterns**: Each connection has a weight, and a neuron's weights can be arranged as a grid where positive weights on a region and negative weights on surrounding pixels make it detect something like an edge. ([08:39](https://www.youtube.com/watch?v=aircAruvnKk&t=519s), [09:18](https://www.youtube.com/watch?v=aircAruvnKk&t=558s))
- **Bias sets the activation threshold**: A bias, such as negative 10, is added to the weighted sum before the sigmoid, determining how large the sum must be before the neuron becomes meaningfully active. ([10:57](https://www.youtube.com/watch?v=aircAruvnKk&t=657s))
- **Learning means finding parameter settings**: Learning means getting the computer to find a valid setting for all weights and biases, and understanding what they mean helps with debugging and challenging assumptions about why the network works. ([12:08](https://www.youtube.com/watch?v=aircAruvnKk&t=728s), [12:42](https://www.youtube.com/watch?v=aircAruvnKk&t=762s))
- **Matrix-vector form of a layer transition**: Weights form a matrix with one row per next-layer neuron, so a layer transition is a matrix-vector product plus a bias vector, followed by a sigmoid applied to each component. ([13:37](https://www.youtube.com/watch?v=aircAruvnKk&t=817s), [14:14](https://www.youtube.com/watch?v=aircAruvnKk&t=854s))
- **The network is just a function**: Each neuron is a function of the previous layer's outputs, and the whole network is a function from 784 input numbers to 10 output numbers. ([14:43](https://www.youtube.com/watch?v=aircAruvnKk&t=883s), [15:22](https://www.youtube.com/watch?v=aircAruvnKk&t=922s))

## Attributed Claims

- The input layer has 784 neurons, one per pixel of the 28x28 image, each holding a grayscale value from 0 (black) to 1 (white); a neuron is described as something holding a number between 0 and 1, its activation. ([02:37](https://www.youtube.com/watch?v=aircAruvnKk&t=157s), [03:08](https://www.youtube.com/watch?v=aircAruvnKk&t=188s))
- The output layer has 10 neurons, one per digit, and between input and output lie two hidden layers of 16 neurons each, an arbitrary choice. ([03:08](https://www.youtube.com/watch?v=aircAruvnKk&t=188s), [03:52](https://www.youtube.com/watch?v=aircAruvnKk&t=232s))
- For a trained network, feeding an image sets the 784 input activations by pixel brightness, which propagates through the layers, and the brightest output neuron is the chosen digit. ([04:58](https://www.youtube.com/watch?v=aircAruvnKk&t=298s))
- The sigmoid (logistic) function maps very negative inputs near 0 and very positive inputs near 1, increasing steadily around 0. ([10:24](https://www.youtube.com/watch?v=aircAruvnKk&t=624s))
- Each hidden neuron has 784 weights and a bias, so the first connection layer has 784×16 weights and 16 biases; the whole network has almost exactly 13,000 weights and biases. ([11:23](https://www.youtube.com/watch?v=aircAruvnKk&t=683s), [12:08](https://www.youtube.com/watch?v=aircAruvnKk&t=728s))
- Relatively few modern networks use sigmoid; ReLU, which takes max(0, a), appears much easier to train and worked very well for very deep networks. *(hedged)* ([17:03](https://www.youtube.com/watch?v=aircAruvnKk&t=1023s), [18:01](https://www.youtube.com/watch?v=aircAruvnKk&t=1081s))

---

## Provenance & Evaluation

- **Video ID:** `aircAruvnKk`
- **Transcript SHA-256:** `fe2eb2e176ee65ab5b8ef02ec598cb47e97b2350931c430e44e4deef88aa0af9`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T08:35:24.495715+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 14/15 (partial=1, unsupported=0)
- **Valid Citations:** 17/25
