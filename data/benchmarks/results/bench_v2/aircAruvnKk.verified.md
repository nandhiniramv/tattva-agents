# But what is a neural network? | Deep learning chapter 1

**Channel:** 3Blue1Brown | **Source:** [YouTube](https://www.youtube.com/watch?v=aircAruvnKk) | **Mode:** `pipeline_b` | **Revisions:** 1 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

The video introduces the structure of a plain vanilla neural network for recognizing handwritten 28x28 digits, covering neurons as activations, layers, weights, biases, and the sigmoid squish. It counts about 13,000 parameters, ties learning to finding good values for them, and presents the compact matrix-vector form and the network as one large function. It closes with a note that ReLU has largely replaced sigmoid in modern networks.

## Key Ideas

- **Easy for brains, hard to program**: Recognizing a low-resolution 28x28 handwritten 3 is effortless for the brain even when pixel values differ greatly, but writing a program to map pixels to a digit is dauntingly difficult. ([00:04](https://www.youtube.com/watch?v=aircAruvnKk&t=4s), [00:28](https://www.youtube.com/watch?v=aircAruvnKk&t=28s))
- **Scope: structure first, learning next**: This video covers only the structure of a plain vanilla neural network with no added frills, and the following video tackles learning. ([01:07](https://www.youtube.com/watch?v=aircAruvnKk&t=67s), [02:05](https://www.youtube.com/watch?v=aircAruvnKk&t=125s))
- **Hoped-for layers of abstraction**: The speaker hopes early layers detect little edges, which light up neurons for loops and long lines, which in turn light up a digit neuron, with the last layer learning which subcomponent combinations form which digits. Such layered abstraction also applies beyond images, as in speech parsing from audio to sounds, syllables, words, and phrases. *(hedged)* ([05:22](https://www.youtube.com/watch?v=aircAruvnKk&t=322s), [06:32](https://www.youtube.com/watch?v=aircAruvnKk&t=392s), [07:40](https://www.youtube.com/watch?v=aircAruvnKk&t=460s), [08:08](https://www.youtube.com/watch?v=aircAruvnKk&t=488s))
- **Weights and weighted sums pick out patterns**: Each connection gets a weight and a neuron computes the weighted sum of previous activations. Positive weights on a pixel region and negative weights on surrounding pixels make the sum largest when the middle is bright and the surroundings darker, picking up an edge. ([08:39](https://www.youtube.com/watch?v=aircAruvnKk&t=519s), [09:18](https://www.youtube.com/watch?v=aircAruvnKk&t=558s), [09:50](https://www.youtube.com/watch?v=aircAruvnKk&t=590s))
- **Sigmoid squish and bias**: The weighted sum is passed through the sigmoid (logistic) function so activation falls between 0 and 1, and the bias, added before the sigmoid, sets how high the sum must be before the neuron becomes meaningfully active. ([10:24](https://www.youtube.com/watch?v=aircAruvnKk&t=624s), [10:57](https://www.youtube.com/watch?v=aircAruvnKk&t=657s))
- **Learning means finding good parameter values**: Learning refers to getting the computer to find a valid setting for all the weights and biases so the network solves the problem, and understanding what they mean helps with improving or challenging the network. ([12:08](https://www.youtube.com/watch?v=aircAruvnKk&t=728s), [12:42](https://www.youtube.com/watch?v=aircAruvnKk&t=762s), [13:04](https://www.youtube.com/watch?v=aircAruvnKk&t=784s))
- **Compact matrix form of a layer transition**: Weights are organized as a matrix with one row per neuron in the next layer, biases as a vector, and a sigmoid is applied to each component, giving a tight expression for going from one layer to the next. This makes the code simpler and faster since many libraries heavily optimize matrix multiplication. ([13:37](https://www.youtube.com/watch?v=aircAruvnKk&t=817s), [14:14](https://www.youtube.com/watch?v=aircAruvnKk&t=854s), [14:43](https://www.youtube.com/watch?v=aircAruvnKk&t=883s))
- **The network as a function**: Each neuron is better thought of as a function of the previous layer's outputs, and the whole network is a function from 784 input numbers to 10 output numbers. ([14:43](https://www.youtube.com/watch?v=aircAruvnKk&t=883s), [15:22](https://www.youtube.com/watch?v=aircAruvnKk&t=922s))

## Attributed Claims

- A neuron holds a number between 0 and 1 called its activation, and the first layer has 784 neurons holding the grayscale values of the 28x28 pixels, from 0 for black to 1 for white. ([02:37](https://www.youtube.com/watch?v=aircAruvnKk&t=157s), [03:08](https://www.youtube.com/watch?v=aircAruvnKk&t=188s))
- The last layer has 10 neurons, one per digit, whose activations between 0 and 1 represent how much the system thinks the image corresponds to that digit. ([03:08](https://www.youtube.com/watch?v=aircAruvnKk&t=188s), [03:52](https://www.youtube.com/watch?v=aircAruvnKk&t=232s))
- The network uses two hidden layers of 16 neurons each, an admittedly arbitrary choice, and activations in one layer determine the activations of the next. ([03:52](https://www.youtube.com/watch?v=aircAruvnKk&t=232s), [04:21](https://www.youtube.com/watch?v=aircAruvnKk&t=261s))
- When an image is fed in, the 784 input neurons light up by pixel brightness, producing patterns through the layers, and the brightest output neuron is the network's choice of digit. ([04:58](https://www.youtube.com/watch?v=aircAruvnKk&t=298s))
- The first-to-second layer connections involve 784 times 16 weights plus 16 biases, and the whole network has almost exactly 13,000 weights and biases. ([11:23](https://www.youtube.com/watch?v=aircAruvnKk&t=683s), [12:08](https://www.youtube.com/watch?v=aircAruvnKk&t=728s))
- Relatively few modern networks use sigmoid; ReLU, the max of zero and a, seems much easier to train and worked very well for very deep networks. *(hedged)* ([17:03](https://www.youtube.com/watch?v=aircAruvnKk&t=1023s), [17:30](https://www.youtube.com/watch?v=aircAruvnKk&t=1050s), [18:01](https://www.youtube.com/watch?v=aircAruvnKk&t=1081s))

---

## Provenance & Evaluation

- **Video ID:** `aircAruvnKk`
- **Transcript SHA-256:** `fe2eb2e176ee65ab5b8ef02ec598cb47e97b2350931c430e44e4deef88aa0af9`
- **Prompt Version:** `2.3`
- **Generated At:** `2026-12-07T08:09:07.314893+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 15/15 (partial=0, unsupported=0)
- **Valid Citations:** 33/33
