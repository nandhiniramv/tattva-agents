# Judge–human agreement

Judge: `anthropic/claude-opus-5-5`. Labelled 50 item(s), skipped 0.

| Measure | Items | Agreement | Cohen's kappa |
|---|---:|---:|---:|
| Verdict (4-way) | n=50 | 66.0% | 0.20 |
| Supported vs not | n=50 | 66.0% | 0.19 |
| Citation supports statement | n=50 | 48.0% | 0.08 |
| Verdict, original items | n=22 | 59.1% | 0.18 |
| Verdict, revised items | n=16 | 75.0% | 0.46 |
| Verdict, unchanged items | n=12 | 66.7% | -0.20 |
| Verdict, claim | n=15 | 60.0% | 0.06 |
| Verdict, idea | n=35 | 68.6% | 0.26 |

*Unchanged* items are identical in both arms; *original* is Baseline A's text of items Pipeline B revised; *revised* is B's text, written from the judge's own suggested fixes.

| Stratum | Judge: supported | Human: supported | Gap |
|---|---:|---:|---:|
| original | 50.0% | 90.9% | -40.9% |
| revised | 62.5% | 75.0% | -12.5% |
| unchanged | 83.3% | 83.3% | +0.0% |

Confusion (rows: judge, columns: human):

| judge \ human | supported | partially_supported | unsupported | contradicted |
|---|---:|---:|---:|---:|
| supported | 28 | 2 | 1 | 0 |
| partially_supported | 14 | 5 | 0 | 0 |
| unsupported | 0 | 0 | 0 | 0 |
| contradicted | 0 | 0 | 0 | 0 |
