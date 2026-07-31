# Thesis experiment runner

## Event-driven RabbitMQ/Redis flow

RabbitMQ carries durable job events between DT and AM. Redis caches job state and
idempotency claims; MongoDB remains the experiment audit store. Queue messages
contain UUIDs and IPFS references, never plaintext G-code or encryption keys.

Start infrastructure:

```powershell
docker compose -f docker-compose.events.yml up -d
$env:REDIS_URL="redis://localhost:6380/0"
```

If Redis is already running locally on port 6379, omit `REDIS_URL`; the services
use that address by default.

### One-command launcher

After starting the external CP-ABE service and Fabric metadata API, the root
launcher starts the local pipeline, captures per-process logs, and can run the
experiment automatically:

```powershell
.\start_event_pipeline.ps1 -DtPassword "DigitalTwin" -RunExperiment `
  -ExperimentId "event-defense-01" -MaxFiles 5 -Repetitions 3 -Concurrency 5
```

JWTs expire after the backend-configured lifetime. Password-based workers and
the runner automatically log in again after a `401/403` and retry once. A fixed
`DT_EVENT_TOKEN` cannot be refreshed; use `DT_EVENT_PASSWORD` for long runs.

Start the existing MongoDB, CP-ABE, Fabric metadata API, anomaly service, backend,
and AM Flask service. Set `ANOMALY_REQUIRED=true`. Then start the two consumers:

```powershell
$env:DT_EVENT_PASSWORD="<DT_User password>"
cd DT_AM_Data_Transfer_Service
python -m backend.event_worker
python -m AM.event_consumer
```

Run a bounded experiment:

```powershell
python experiments/run_event_experiments.py `
  --benign-dir experiments/data/raw-gcode/benign `
  --malicious-dir experiments/data/raw-gcode/malicious `
  --password "<DT_User password>" `
  --max-files 5 --repetitions 3 --concurrency 5 --tamper `
  --experiment-id event-defense-01 `
  --output-dir experiments/results/event-defense-01
```

The output contains `report.json` and `operations.csv`, including throughput,
p50/p95/p99 end-to-end latency, failures, anomaly confusion matrix, transaction
UUIDs, CIDs, and the asynchronous blockchain/IPFS tamper result.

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
