# StatQuest: Random Forests Part 2: Missing data and clustering

**Channel:** StatQuest with Josh Starmer | **Source:** [YouTube](https://www.youtube.com/watch?v=mIlw5j3WyVk) | **Mode:** `baseline_a` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

The video explains two ways random forests handle missing data: refining guesses for missing values in the training data, and classifying a new sample that has missing values. The first method uses a proximity matrix built from shared leaf nodes, which can also be turned into a distance matrix for heat maps and MDS plots. The second method makes one copy of the sample per class label, fills in the missing values, and picks the copy the forest labels correctly more often.

## Key Ideas

- **Two types of missing data**: Random forests handle missing data in the original training dataset and missing data in a new sample to be categorized. ([00:00](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=0s))
- **Iterative refinement of guesses**: For missing training data, random forests make an initial, possibly bad guess and gradually refine it until it is hopefully a good guess. *(hedged)* ([00:40](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=40s))
- **Proximity matrix from shared leaf nodes**: A proximity matrix with a row and column per sample adds one for each pair sharing a leaf node in each tree, then divides by the total number of trees. ([03:07](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=187s), [03:58](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=238s))
- **Proximity-based refinement of missing values**: A categorical guess is the category with the greater average proximity to the sample. A numeric guess is a weighted average of other samples' values, weighted by proximity divided by the sum of proximities. ([04:38](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=278s), [05:31](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=331s))
- **Proximity as a distance matrix**: Since a proximity of 1 means samples are as close as possible, 1 minus proximity gives a distance matrix. ([07:08](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=428s))
- **Heat maps and MDS plots**: The distance matrix works for any data type that can be used to build a tree, so it can be used to draw heat maps or MDS plots of how samples relate. ([07:54](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=474s), [08:39](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=519s))
- **Classifying a new sample with missing data**: Create one copy of the sample per class label, fill in the missing values iteratively, and run both copies down all the trees in the forest. ([09:18](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=558s))
- **Winner is the copy labeled correctly most often**: The option the forest labels correctly more often wins, which fills in the missing data and classifies the sample. ([09:53](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=593s))

## Attributed Claims

- The initial guess for a missing categorical value is the most common value among samples with the same outcome, and for a numeric value it is the median among those samples. ([00:40](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=40s), [01:21](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=81s))
- In random forests, two samples are considered similar if they end up at the same leaf node when run down a tree. ([02:10](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=130s))
- Building a forest, recalculating proximities, and updating missing values is repeated six or seven times until the values converge and stop changing. ([06:22](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=382s))
- In the example, the 'yes' option was correctly labeled in all three trees, while the 'no' option was correctly labeled in only one tree. ([09:18](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=558s), [09:53](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=593s))

---

## Provenance & Evaluation

- **Video ID:** `mIlw5j3WyVk`
- **Transcript SHA-256:** `4f50adfde373b0b209634ea054d9e8663c2b2e0a34f70f86a7ba43e11cc8df28`
- **Prompt Version:** `2.2`
- **Generated At:** `2026-12-05T08:27:24.141756+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 13/13 (partial=0, unsupported=0)
- **Valid Citations:** 17/17
