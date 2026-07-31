import json
import os
import time
import uuid
from pathlib import Path

import pika
import requests

from eventing import RABBITMQ_URL, claim_once, declare_queue, publish, release_claim, set_job
from observability import record_event


ANALYSIS_QUEUE = os.getenv("DT_ANALYSIS_QUEUE", "gcode.analysis.requested")
AM_QUEUE = os.getenv("AM_DELIVERY_QUEUE", "gcode.ready.for.am")
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:5000")
DT_USERNAME = os.getenv("DT_EVENT_USERNAME", "DT_User")
DT_PASSWORD = os.getenv("DT_EVENT_PASSWORD")
SERVICE_TOKEN = os.getenv("DT_EVENT_TOKEN")
MAX_RETRIES = int(os.getenv("EVENT_MAX_RETRIES", "3"))


class TokenProvider:
    def __init__(self):
        self.value = SERVICE_TOKEN

    def refresh(self):
        if SERVICE_TOKEN:
            raise RuntimeError("DT_EVENT_TOKEN expired; use DT_EVENT_PASSWORD for automatic refresh")
        if not DT_PASSWORD:
            raise RuntimeError("Set DT_EVENT_TOKEN or DT_EVENT_PASSWORD for the DT event worker")
        response = requests.post(
            f"{BACKEND_URL}/login",
            json={"username": DT_USERNAME, "password": DT_PASSWORD}, timeout=30,
        )
        response.raise_for_status()
        self.value = response.json()["token"]
        return self.value

    def get(self):
        return self.value or self.refresh()


def process(event, tokens):
    job_id = event["job_id"]
    if not claim_once(job_id, "dt_processing"):
        return
    started = time.perf_counter()
    path = Path(event["staged_path"])
    remove_staged_file = False
    try:
        set_job(job_id, status="analyzing", dt_started_at=time.time())
        def upload(bearer):
            with path.open("rb") as stream:
                return requests.post(
                    f"{BACKEND_URL}/upload-gcode",
                    headers={"Authorization": f"Bearer {bearer}",
                             "X-Experiment-ID": event.get("experiment_id", "")},
                    files={"file": (event["filename"], stream, "text/x-gcode")},
                    data={"material": event.get("material", "PLA"),
                          "experiment_id": event.get("experiment_id", "")}, timeout=600,
                )

        response = upload(tokens.get())
        if response.status_code in {401, 403} and not SERVICE_TOKEN:
            response = upload(tokens.refresh())
        body = response.json()
        if response.status_code == 422 and body.get("stage") == "anomaly_analysis":
            set_job(job_id, status="rejected_malicious", terminal=True,
                    anomaly_analysis=body.get("anomaly_analysis"), dt_completed_at=time.time(),
                    completed_at=time.time())
            record_event("dt_event_worker", "event_pipeline", "success",
                         experiment_id=event.get("experiment_id"), request_id=job_id,
                         duration_ms=(time.perf_counter() - started) * 1000,
                         details={"outcome": "rejected_malicious"})
            remove_staged_file = True
            return
        if not response.ok:
            raise RuntimeError(
                f"backend upload failed ({response.status_code}): {json.dumps(body, default=str)}"
            )
        result = {
            "status": "queued_for_am",
            "transaction_id": body["tx_id"],
            "file_hash": body["file_hash"],
            "data_id": body["data_id"],
            "anomaly_analysis": body.get("anomaly_analysis"),
            "owner": DT_USERNAME,
            "dt_completed_at": time.time(),
        }
        set_job(job_id, **result)
        publish(AM_QUEUE, {
            "event_id": str(uuid.uuid4()),
            "event_type": "gcode.ready.for.am",
            "job_id": job_id,
            "experiment_id": event.get("experiment_id"),
            "request_id": event.get("request_id"),
            "filename": event["filename"],
            "sender": DT_USERNAME,
            "owner": DT_USERNAME,
            "attempt": 1,
            **{key: result[key] for key in ("transaction_id", "file_hash", "data_id")},
        })
        record_event("dt_event_worker", "event_pipeline", "success",
                     experiment_id=event.get("experiment_id"), transaction_id=body["tx_id"],
                     request_id=job_id, duration_ms=(time.perf_counter() - started) * 1000,
                     details={"outcome": "queued_for_am"})
        remove_staged_file = True
    except Exception as exc:
        release_claim(job_id, "dt_processing")
        retrying = int(event.get("attempt", 1)) < MAX_RETRIES
        set_job(job_id, status="dt_retrying" if retrying else "dt_failed",
                error=str(exc), terminal=not retrying,
                **({} if retrying else {"completed_at": time.time()}))
        record_event("dt_event_worker", "event_pipeline", "failure",
                     experiment_id=event.get("experiment_id"), request_id=job_id,
                     duration_ms=(time.perf_counter() - started) * 1000, details={"error": str(exc)})
        raise
    finally:
        if remove_staged_file and path.exists() and os.getenv("KEEP_EVENT_STAGING", "false").lower() not in {"1", "true", "yes"}:
            path.unlink()


def main():
    tokens = TokenProvider()
    tokens.get()
    connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
    channel = connection.channel()
    declare_queue(channel, ANALYSIS_QUEUE)
    channel.basic_qos(prefetch_count=int(os.getenv("DT_WORKER_PREFETCH", "1")))

    def callback(ch, method, properties, body):
        event = json.loads(body)
        try:
            process(event, tokens)
            ch.basic_ack(method.delivery_tag)
        except Exception:
            attempt = int(event.get("attempt", 1))
            if attempt < MAX_RETRIES:
                event["attempt"] = attempt + 1
                publish(ANALYSIS_QUEUE, event)
                ch.basic_ack(method.delivery_tag)
            else:
                ch.basic_nack(method.delivery_tag, requeue=False)

    channel.basic_consume(ANALYSIS_QUEUE, callback, auto_ack=False)
    print(f"DT event worker consuming {ANALYSIS_QUEUE}")
    channel.start_consuming()


if __name__ == "__main__":
    main()
