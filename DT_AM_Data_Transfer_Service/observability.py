import datetime
import json
import logging
import os
import time
import uuid
from contextlib import contextmanager

from pymongo import MongoClient


MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/DigitalTwin")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "DigitalTwin")
_client = MongoClient(MONGO_URI, connect=False)
_events = _client[MONGO_DB_NAME]["ExperimentEvents"]
logger = logging.getLogger("experiment-events")


def new_id():
    return str(uuid.uuid4())


def record_event(service, stage, status, *, experiment_id=None,
                 transaction_id=None, request_id=None, duration_ms=None,
                 byte_count=None, details=None):
    event = {
        "event_id": new_id(),
        "experiment_id": experiment_id,
        "transaction_id": transaction_id,
        "request_id": request_id,
        "service": service,
        "stage": stage,
        "status": status,
        "duration_ms": float(duration_ms) if duration_ms is not None else None,
        "byte_count": int(byte_count) if byte_count is not None else None,
        "details": details or {},
        "timestamp": datetime.datetime.now(datetime.timezone.utc),
    }
    _events.insert_one(event.copy())
    printable = {**event, "timestamp": event["timestamp"].isoformat()}
    print("[EXPERIMENT_EVENT] " + json.dumps(printable, default=str, sort_keys=True))
    return printable


@contextmanager
def measured_stage(service, stage, *, experiment_id=None,
                   transaction_id=None, request_id=None, byte_count=None,
                   details=None):
    started = time.perf_counter()
    try:
        yield
    except Exception as exc:
        record_event(
            service, stage, "failure", experiment_id=experiment_id,
            transaction_id=transaction_id, request_id=request_id,
            duration_ms=(time.perf_counter() - started) * 1000,
            byte_count=byte_count,
            details={**(details or {}), "error": str(exc)},
        )
        raise
    else:
        record_event(
            service, stage, "success", experiment_id=experiment_id,
            transaction_id=transaction_id, request_id=request_id,
            duration_ms=(time.perf_counter() - started) * 1000,
            byte_count=byte_count, details=details,
        )


def experiment_summary(experiment_id):
    match = {"experiment_id": experiment_id}
    events = list(_events.find(match, {"_id": 0}).sort("timestamp", 1))
    successful = sum(event["status"] == "success" for event in events)
    failures = sum(event["status"] == "failure" for event in events)
    by_stage = {}
    for event in events:
        bucket = by_stage.setdefault(event["stage"], {
            "count": 0, "success": 0, "failure": 0, "durations_ms": []
        })
        bucket["count"] += 1
        bucket[event["status"]] = bucket.get(event["status"], 0) + 1
        if event.get("duration_ms") is not None:
            bucket["durations_ms"].append(event["duration_ms"])

    for bucket in by_stage.values():
        values = sorted(bucket.pop("durations_ms"))
        if values:
            bucket["latency_ms"] = {
                "min": values[0],
                "mean": sum(values) / len(values),
                "p50": values[int(0.50 * (len(values) - 1))],
                "p95": values[int(0.95 * (len(values) - 1))],
                "max": values[-1],
            }

    timestamps = [event["timestamp"] for event in events]
    elapsed = (max(timestamps) - min(timestamps)).total_seconds() if len(timestamps) > 1 else 0.0
    completed = sum(
        event["stage"] in {"upload_total", "send_total"} and event["status"] == "success"
        for event in events
    )
    return {
        "experiment_id": experiment_id,
        "event_count": len(events),
        "success_events": successful,
        "failure_events": failures,
        "elapsed_seconds": elapsed,
        "completed_operations": completed,
        "throughput_operations_per_second": completed / elapsed if elapsed > 0 else None,
        "by_stage": by_stage,
        "events": events,
    }
