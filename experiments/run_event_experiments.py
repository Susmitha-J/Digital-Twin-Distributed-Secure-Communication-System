import argparse
import csv
import json
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests


TERMINAL = {"am_completed", "rejected_malicious", "dt_failed", "am_failed", "queue_publish_failed", "tamper_detected"}


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[int(fraction * (len(ordered) - 1))]


def latency_summary(values):
    return {
        "count": len(values), "min": min(values) if values else None,
        "mean": statistics.mean(values) if values else None,
        "p50": percentile(values, 0.50), "p95": percentile(values, 0.95),
        "p99": percentile(values, 0.99), "max": max(values) if values else None,
    }


class EventRunner:
    def __init__(self, args):
        self.args = args
        self.experiment_id = args.experiment_id or str(uuid.uuid4())
        self.session = requests.Session()
        self.token = args.token or self.login()

    @property
    def headers(self):
        return {"Authorization": f"Bearer {self.token}", "X-Experiment-ID": self.experiment_id}

    def login(self):
        response = self.session.post(f"{self.args.backend_url}/login",
                                     json={"username": self.args.username, "password": self.args.password}, timeout=30)
        response.raise_for_status()
        return response.json()["token"]

    def request(self, method, url, **kwargs):
        kwargs["headers"] = self.headers
        response = self.session.request(method, url, **kwargs)
        if response.status_code in {401, 403} and not self.args.token:
            self.token = self.login()
            kwargs["headers"] = self.headers
            response = self.session.request(method, url, **kwargs)
        return response

    def status(self, job_id):
        response = self.request("GET", f"{self.args.backend_url}/events/jobs/{job_id}", timeout=30)
        response.raise_for_status()
        return response.json()

    def wait(self, job_id):
        deadline = time.monotonic() + self.args.timeout
        while time.monotonic() < deadline:
            state = self.status(job_id)
            if state.get("terminal") or state.get("status") in TERMINAL:
                return state
            time.sleep(self.args.poll_interval)
        return {**self.status(job_id), "status": "timed_out", "terminal": True}

    def submit(self, path, expected_malicious, iteration):
        started = time.perf_counter()
        remote_name = f"event-{uuid.uuid4()}-{path.name}"
        try:
            def upload():
                with path.open("rb") as stream:
                    return self.session.post(
                        f"{self.args.backend_url}/events/gcodes", headers=self.headers,
                        files={"file": (remote_name, stream, "text/x-gcode")},
                        data={"material": self.args.material, "experiment_id": self.experiment_id}, timeout=60,
                    )

            response = upload()
            if response.status_code in {401, 403} and not self.args.token:
                self.token = self.login()
                response = upload()
            response.raise_for_status()
            accepted = response.json()
            state = self.wait(accepted["job_id"])
            elapsed_ms = (time.perf_counter() - started) * 1000
            predicted_malicious = state.get("status") == "rejected_malicious"
            submitted_at = state.get("submitted_at")
            dt_started_at = state.get("dt_started_at")
            dt_completed_at = state.get("dt_completed_at")
            am_started_at = state.get("am_started_at")
            completed_at = state.get("completed_at")
            return {
                "job_id": accepted["job_id"], "source_path": str(path), "remote_name": remote_name,
                "expected_malicious": expected_malicious, "predicted_malicious": predicted_malicious,
                "prediction_correct": predicted_malicious == expected_malicious,
                "iteration": iteration, "outcome": state.get("status"), "end_to_end_latency_ms": elapsed_ms,
                "submitted_at": submitted_at, "dt_started_at": dt_started_at,
                "dt_completed_at": dt_completed_at, "am_started_at": am_started_at,
                "completed_at": completed_at,
                "analysis_queue_wait_ms": (dt_started_at - submitted_at) * 1000 if submitted_at and dt_started_at else None,
                "dt_processing_ms": (dt_completed_at - dt_started_at) * 1000 if dt_started_at and dt_completed_at else None,
                "am_queue_wait_ms": (am_started_at - dt_completed_at) * 1000 if dt_completed_at and am_started_at else None,
                "am_processing_ms": (completed_at - am_started_at) * 1000 if am_started_at and completed_at else None,
                "transaction_id": state.get("transaction_id"),
                "file_hash": state.get("file_hash"), "error": state.get("error"),
            }
        except Exception as exc:
            return {"source_path": str(path), "expected_malicious": expected_malicious,
                    "iteration": iteration, "outcome": "runner_failure", "error": str(exc),
                    "end_to_end_latency_ms": (time.perf_counter() - started) * 1000}

    def tamper(self, accepted):
        response = self.request(
            "POST", f"{self.args.backend_url}/events/jobs/{accepted['job_id']}/tamper", timeout=30,
        )
        response.raise_for_status()
        started = time.perf_counter()
        state = self.wait(response.json()["job_id"])
        return {"job_id": state["job_id"], "source_job_id": accepted["job_id"],
                "outcome": state.get("status"), "detected": state.get("status") == "tamper_detected",
                "latency_ms": (time.perf_counter() - started) * 1000, "error": state.get("error")}

    def execute(self):
        cases = []
        for expected, root in ((False, self.args.benign_dir), (True, self.args.malicious_dir)):
            if root:
                paths = sorted(Path(root).rglob("*.gcode"))[:self.args.max_files]
                for path in paths:
                    cases.extend((path, expected, iteration) for iteration in range(self.args.repetitions))
        wall_started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=self.args.concurrency) as pool:
            results = list(future.result() for future in as_completed([pool.submit(self.submit, *case) for case in cases]))
        wall_seconds = time.perf_counter() - wall_started
        delivered = [row for row in results if row["outcome"] == "am_completed"]
        tamper = self.tamper(delivered[0]) if self.args.tamper and delivered else None
        bad = [row for row in results if row["expected_malicious"]]
        good = [row for row in results if not row["expected_malicious"]]
        tp = sum(row.get("predicted_malicious", False) for row in bad)
        fp = sum(row.get("predicted_malicious", False) for row in good)
        latencies = [row["end_to_end_latency_ms"] for row in results if row.get("outcome") != "runner_failure"]
        stage_summaries = {
            field: latency_summary([row[field] for row in results if row.get(field) is not None])
            for field in ("analysis_queue_wait_ms", "dt_processing_ms", "am_queue_wait_ms", "am_processing_ms")
        }
        configuration = vars(self.args).copy()
        if configuration.get("password"):
            configuration["password"] = "[REDACTED]"
        if configuration.get("token"):
            configuration["token"] = "[REDACTED]"
        return {
            "experiment_id": self.experiment_id, "configuration": configuration,
            "wall_seconds": wall_seconds, "submitted_gcodes": len(results),
            "throughput_gcodes_per_second": len(results) / wall_seconds if wall_seconds else None,
            "delivered_to_am": len(delivered), "malicious_rejected": sum(r["outcome"] == "rejected_malicious" for r in results),
            "failures": sum(r["outcome"] in {"dt_failed", "am_failed", "runner_failure", "timed_out"} for r in results),
            "end_to_end_latency_ms": latency_summary(latencies),
            "stage_latency_ms": stage_summaries,
            "anomaly_confusion_matrix": {"tp": tp, "fn": len(bad) - tp, "fp": fp, "tn": len(good) - fp},
            "tamper_test": tamper, "results": results,
        }


def write_outputs(report, output_dir):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    fields = sorted({key for row in report["results"] for key in row})
    with (output / "operations.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(report["results"])


def parse_args():
    parser = argparse.ArgumentParser(description="Run RabbitMQ/Redis event-driven G-code experiments")
    parser.add_argument("--benign-dir")
    parser.add_argument("--malicious-dir")
    parser.add_argument("--backend-url", default="http://localhost:5000")
    parser.add_argument("--username", default="DT_User")
    parser.add_argument("--password")
    parser.add_argument("--token")
    parser.add_argument("--material", default="PLA")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--max-files", type=int, default=5)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--poll-interval", type=float, default=0.5)
    parser.add_argument("--tamper", action="store_true")
    parser.add_argument("--experiment-id")
    parser.add_argument("--output-dir", default="experiments/results/event-latest")
    args = parser.parse_args()
    if not args.token and not args.password:
        parser.error("provide --token or --password")
    if not args.benign_dir and not args.malicious_dir:
        parser.error("provide at least one sample directory")
    return args


if __name__ == "__main__":
    arguments = parse_args()
    report = EventRunner(arguments).execute()
    write_outputs(report, arguments.output_dir)
    print(json.dumps({key: value for key, value in report.items() if key != "results"}, indent=2, default=str))
