# StatQuest: Random Forests Part 2: Missing data and clustering

**Channel:** StatQuest with Josh Starmer | **Source:** [YouTube](https://www.youtube.com/watch?v=mIlw5j3WyVk) | **Mode:** `pipeline_b` | **Revisions:** 0 | **Model:** `anthropic/claude-sonnet-5-5`
**Quality Gate:** `PASS` | **Groundedness:** 100.0% | **Attribution Accuracy:** 100.0% | **Unsupported Assertions:** 0.0%

## Summary

The video explains how random forests handle missing data, both in the original training dataset and in a new sample to be classified. It describes using a proximity matrix, built from samples sharing leaf nodes, to iteratively refine initial guesses, and shows that the matrix can become a distance matrix for heat maps and MDS plots. It ends with classifying a new sample with missing data by making two labeled copies and keeping the one the forest labels correctly more often.

## Key Ideas

- **Two types of missing data**: Random forests consider missing data in the original dataset used to build the forest, and missing data in a new sample to be categorized. ([00:00](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=0s))
- **Iterative refinement of guesses**: For missing data in the original dataset, the approach is to make an initial, possibly bad guess and then gradually refine it until it is hopefully good. *(hedged)* ([00:40](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=40s))
- **Similarity via shared leaf nodes**: Two samples are considered similar if they end up at the same leaf node when run down a tree. ([02:10](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=130s))
- **Proximity matrix accumulation**: A proximity matrix with a row and column per sample adds one for each pair sharing a leaf node on each tree, and after all trees the values are divided by the total number of trees. ([03:07](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=187s), [03:58](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=238s))
- **Proximity-based imputation**: For a categorical value, compare the average proximity of yes samples to no samples and pick the larger; for a numeric value, use a weighted average with weights equal to each sample's proximity divided by the sum of proximities. ([04:38](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=278s), [05:31](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=331s))
- **Proximity matrix as a distance matrix**: After dividing by the number of trees, the largest proximity is 1, so 1 minus the proximity gives a distance matrix. ([07:08](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=428s))
- **Two copies for a new sample**: To handle missing data in a new sample, make two copies, one labeled as having heart disease and one as not, and use the iterative method to guess the missing values in each. ([09:18](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=558s))
- **Choosing the copy by correct labeling**: Both copies are run down the trees, and the one correctly labeled by the forest the most times is chosen. ([09:18](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=558s), [09:53](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=593s))

## Attributed Claims

- The initial guess for a categorical missing value is the most common value among samples with the same outcome (here 'no' for blocked arteries), and for a numeric value it is the median of those samples (167.5 for weight). ([00:40](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=40s), [01:21](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=81s))
- Building a forest, recalculating proximities and updating the missing values is repeated six or seven times until the values stop changing. ([06:22](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=382s))
- Because a distance matrix can be derived, a heat map or MDS plot can show how samples relate regardless of data type, as long as the data can be used to make a tree. ([07:54](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=474s), [08:39](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=519s))
- In the example, one option was correctly labeled yes in all three trees, while the other was correctly labeled no in only one tree, so the first option wins. ([09:53](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=593s))
- This procedure both fills in the missing data and classifies the new sample. ([09:53](https://www.youtube.com/watch?v=mIlw5j3WyVk&t=593s))

---

## Provenance & Evaluation

- **Video ID:** `mIlw5j3WyVk`
- **Transcript SHA-256:** `4f50adfde373b0b209634ea054d9e8663c2b2e0a34f70f86a7ba43e11cc8df28`
- **Prompt Version:** `2.3`
- **Generated At:** `2026-12-07T08:39:27.038469+00:00`
- **Judge Model:** `anthropic/claude-opus-5-5` (prompt `2.1`)
- **Supported Items:** 14/14 (partial=0, unsupported=0)
- **Valid Citations:** 18/18
