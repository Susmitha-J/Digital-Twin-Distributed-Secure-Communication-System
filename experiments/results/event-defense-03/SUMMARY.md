# Event defense experiment 03

This run submitted 21 G-code operations with concurrency 5 and three repetitions
per source file. It completed without operational failures.

## Results

| Metric | Result |
|---|---:|
| Delivered to AM | 18 |
| Rejected as malicious | 3 |
| Operational failures | 0 |
| Throughput | 0.0487 G-code/s |
| End-to-end mean latency | 95.50 s |
| End-to-end p50 latency | 93.49 s |
| End-to-end p95 latency | 149.91 s |
| Analysis-queue mean wait | 52.96 s |
| DT mean processing | 13.50 s |
| AM-queue mean wait | 13.29 s |
| AM mean processing | 16.59 s |

The anomaly confusion matrix was TP=3, FN=9, FP=0, TN=9. The AM-side
bit-modified encrypted-bundle experiment was detected successfully in 17.97 s.

These measurements are a single local development-server run and must not be
presented as production performance. The high false-negative count also shows
that detection performance depends strongly on whether malicious samples match
the trained feature distribution and thresholds.
