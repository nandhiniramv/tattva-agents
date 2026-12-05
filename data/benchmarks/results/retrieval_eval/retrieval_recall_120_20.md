# Retrieval recall@k against gold annotation spans

- Embedding: `chroma/all-MiniLM-L6-v2` · Chunking: 120/20 words · Cut-off: distance <= 0.9
- Hit = a retrieved passage's time range overlaps the gold span. Query = the gold text (annotator's wording).

| Items | Cut-off | n | R@1 | R@3 | R@5 | R@10 | MRR |
|---|---|---:|---:|---:|---:|---:|---:|
| all | none | 150 | 71.3% | 90.7% | 94.7% | 98.7% | 0.817 |
| all | 0.90 | 150 | 71.3% | 90.7% | 94.7% | 98.7% | 0.817 |
| key_idea | none | 100 | 69.0% | 91.0% | 95.0% | 100.0% | 0.805 |
| key_idea | 0.90 | 100 | 69.0% | 91.0% | 95.0% | 100.0% | 0.805 |
| claim | none | 50 | 76.0% | 90.0% | 94.0% | 96.0% | 0.841 |
| claim | 0.90 | 50 | 76.0% | 90.0% | 94.0% | 96.0% | 0.841 |

## Per video (all items, pipeline setting: k=5 with cut-off)

| Video | n | R@5 no cut-off | R@5 with cut-off | MRR |
|---|---:|---:|---:|---:|
| `31GUkCBD-Uc` | 15 | 100.0% | 100.0% | 0.933 |
| `OYvlznJ4IZQ` | 15 | 93.3% | 93.3% | 0.867 |
| `aircAruvnKk` | 15 | 93.3% | 93.3% | 0.788 |
| `eMlx5fFNoYc` | 15 | 100.0% | 100.0% | 0.608 |
| `hX140a5klW0` | 15 | 100.0% | 100.0% | 0.900 |
| `i1tZN41VKcE` | 15 | 93.3% | 93.3% | 0.796 |
| `iVCDIOf7vXw` | 15 | 100.0% | 100.0% | 0.967 |
| `kCc8FmEb1nY` | 15 | 80.0% | 80.0% | 0.625 |
| `mIlw5j3WyVk` | 15 | 93.3% | 93.3% | 0.798 |
| `wjZofJX0v4M` | 15 | 93.3% | 93.3% | 0.888 |
