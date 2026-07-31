import argparse
import csv
import json
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[int(fraction * (len(ordered) - 1))]


def latency_summary(values):
    return {
        "count": len(values),
        "min": min(values) if values else None,
        "mean": statistics.mean(values) if values else None,
        "median": statistics.median(values) if values else None,
        "p95": percentile(values, 0.95),
        "max": max(values) if values else None,
    }


class DefenseRunner:
    def __init__(self, args):
        self.args = args
        self.experiment_id = args.experiment_id or str(uuid.uuid4())
        self.session = requests.Session()
        self.token = args.token or self.login()
        self.results = []

    @property
    def headers(self):
        return {
            "Authorization": f"Bearer {self.token}",
            "X-Experiment-ID": self.experiment_id,
        }

    def login(self):
        response = self.session.post(
            f"{self.args.backend_url}/login",
            json={"username": self.args.username, "password": self.args.password},
            timeout=30,
        )
        response.raise_for_status()
        return response.json()["token"]

    def run_file(self, path, expected_malicious, iteration):
        operation_id = str(uuid.uuid4())
        remote_name = f"exp-{operation_id}-{path.name}"
        row = {
            "experiment_id": self.experiment_id,
            "operation_id": operation_id,
            "source_path": str(path),
            "remote_name": remote_name,
            "expected_malicious": expected_malicious,
            "iteration": iteration,
        }
        content = path.read_bytes()
        started = time.perf_counter()
        try:
            response = self.session.post(
                f"{self.args.backend_url}/upload-gcode",
                headers=self.headers,
                files={"file": (remote_name, content, "text/x-gcode")},
                data={"material": self.args.material, "experiment_id": self.experiment_id},
                timeout=self.args.timeout,
            )
            row["upload_latency_ms"] = (time.perf_counter() - started) * 1000
            row["upload_status"] = response.status_code
            row["upload_body"] = response.json()
            anomaly_rejected = response.status_code == 422 and response.json().get("stage") == "anomaly_analysis"
            row["anomaly_rejected"] = anomaly_rejected
            row["prediction_correct"] = anomaly_rejected == expected_malicious

            if not response.ok:
                row["outcome"] = "expected_anomaly_rejection" if anomaly_rejected else "upload_failure"
                return row

            upload = response.json()
            row.update({
                "transaction_id": upload.get("tx_id"),
                "file_hash": upload.get("file_hash"),
                "data_id": upload.get("data_id"),
            })
            send_started = time.perf_counter()
            send_response = self.session.post(
                f"{self.args.backend_url}/send-gcode",
                headers=self.headers,
                json={"file_name": remote_name},
                timeout=self.args.timeout,
            )
            row["send_latency_ms"] = (time.perf_counter() - send_started) * 1000
            row["send_status"] = send_response.status_code
            row["send_body"] = send_response.json()
            row["outcome"] = "passed_end_to_end" if send_response.ok else "send_failure"
            return row
        except Exception as exc:
            row["outcome"] = "runner_failure"
            row["error"] = str(exc)
            return row

    def run_tamper_test(self, accepted_row):
        cid = accepted_row["file_hash"]
        encrypted = bytearray(requests.get(f"{self.args.pinata_gateway}/{cid}", timeout=120).content)
        if not encrypted:
            raise RuntimeError("IPFS returned an empty encrypted object")
        encrypted[len(encrypted) // 2] ^= 0x01
        started = time.perf_counter()
        response = requests.post(
            f"{self.args.am_url}/receive",
            files={"file": ("tampered.cpabe", bytes(encrypted), "application/vnd.cpabe.bundle")},
            data={
                "data_id": accepted_row["data_id"],
                "sender": self.args.username,
                "transaction_id": accepted_row["transaction_id"],
                "file_hash": cid,
                "owner": self.args.username,
                "request_id": str(uuid.uuid4()),
                "experiment_id": self.experiment_id,
            },
            timeout=self.args.timeout,
        )
        return {
            "experiment_id": self.experiment_id,
            "test": "encrypted_bundle_tamper",
            "status": response.status_code,
            "detected": response.status_code == 403,
            "latency_ms": (time.perf_counter() - started) * 1000,
            "response": response.json(),
        }

    def execute(self):
        cases = []
        for malicious, root in ((False, self.args.benign_dir), (True, self.args.malicious_dir)):
            if root:
                for path in sorted(Path(root).rglob("*.gcode")):
                    for iteration in range(self.args.repetitions):
                        cases.append((path, malicious, iteration))

        wall_started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=self.args.concurrency) as pool:
            futures = [pool.submit(self.run_file, *case) for case in cases]
            for future in as_completed(futures):
                self.results.append(future.result())
        wall_seconds = time.perf_counter() - wall_started

        accepted = [row for row in self.results if row.get("outcome") == "passed_end_to_end"]
        tamper = self.run_tamper_test(accepted[0]) if self.args.tamper and accepted else None
        summary_response = self.session.get(
            f"{self.args.backend_url}/experiments/{self.experiment_id}/summary",
            headers=self.headers,
            timeout=60,
        )
        server_summary = summary_response.json() if summary_response.ok else {"error": summary_response.text}

        expected_bad = [row for row in self.results if row["expected_malicious"]]
        expected_good = [row for row in self.results if not row["expected_malicious"]]
        tp = sum(row.get("anomaly_rejected", False) for row in expected_bad)
        fn = len(expected_bad) - tp
        fp = sum(row.get("anomaly_rejected", False) for row in expected_good)
        tn = len(expected_good) - fp
        upload_latencies = [row["upload_latency_ms"] for row in self.results if "upload_latency_ms" in row]
        send_latencies = [row["send_latency_ms"] for row in self.results if "send_latency_ms" in row]
        report = {
            "experiment_id": self.experiment_id,
            "configuration": vars(self.args),
            "wall_seconds": wall_seconds,
            "submitted_gcodes": len(self.results),
            "end_to_end_passed": len(accepted),
            "operational_failures": sum(row.get("outcome") in {"upload_failure", "send_failure", "runner_failure"} for row in self.results),
            "throughput_gcodes_per_second": len(self.results) / wall_seconds if wall_seconds else None,
            "upload_latency_ms": latency_summary(upload_latencies),
            "send_latency_ms": latency_summary(send_latencies),
            "anomaly_confusion_matrix": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
            "tamper_test": tamper,
            "server_metrics": server_summary,
            "results": self.results,
        }
        return report


def write_outputs(report, output_dir):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    rows = report["results"]
    fields = sorted({key for row in rows for key in row if key not in {"upload_body", "send_body"}})
    with open(output / "operations.csv", "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fields})


def parse_args():
    parser = argparse.ArgumentParser(description="Run thesis defense end-to-end experiments")
    parser.add_argument("--benign-dir")
    parser.add_argument("--malicious-dir")
    parser.add_argument("--backend-url", default="http://localhost:5000")
    parser.add_argument("--am-url", default="http://localhost:5002")
    parser.add_argument("--pinata-gateway", default="https://gateway.pinata.cloud/ipfs")
    parser.add_argument("--username", default="DT_User")
    parser.add_argument("--password")
    parser.add_argument("--token")
    parser.add_argument("--material", default="PLA")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--tamper", action="store_true")
    parser.add_argument("--experiment-id")
    parser.add_argument("--output-dir", default="experiments/results/latest")
    args = parser.parse_args()
    if not args.token and not args.password:
        parser.error("provide --token or --password")
    if not args.benign_dir and not args.malicious_dir:
        parser.error("provide --benign-dir and/or --malicious-dir")
    return args


if __name__ == "__main__":
    arguments = parse_args()
    result = DefenseRunner(arguments).execute()
    write_outputs(result, arguments.output_dir)
    print(json.dumps({key: value for key, value in result.items() if key != "results"}, indent=2, default=str))
