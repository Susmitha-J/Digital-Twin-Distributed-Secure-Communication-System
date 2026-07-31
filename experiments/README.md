# Thesis experiment runner

The runner submits known-benign and known-malicious G-code, measures client and server latency, calculates throughput and an anomaly confusion matrix, records operational failures, and optionally sends a one-bit-modified encrypted bundle directly to AM to test Fabric/IPFS tamper rejection.

Use `ANOMALY_REQUIRED=true` for experiments. A missing model or unsupported G-code must be a failure rather than a skipped analysis.

```powershell
python experiments/run_defense_experiments.py `
  --benign-dir C:\experiment-data\benign `
  --malicious-dir C:\experiment-data\malicious `
  --username DT_User `
  --password '<password>' `
  --repetitions 10 `
  --concurrency 4 `
  --tamper `
  --output-dir experiments\results\defense-run-01
```

Outputs:

- `report.json`: configuration, throughput, latency summaries, failures, confusion matrix, tamper result and server-stage metrics.
- `operations.csv`: one record per submitted G-code.
- MongoDB `DigitalTwin.ExperimentEvents`: detailed service-side stage events.

Do not mix dataset preparation, threshold selection, or model tuning data with defense evaluation inputs. Keep all layers from a source object in only one partition.
