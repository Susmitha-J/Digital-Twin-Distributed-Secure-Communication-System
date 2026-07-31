import json
import os
import time

import pika
import requests

from eventing import RABBITMQ_URL, claim_once, declare_queue, publish, release_claim, set_job
from observability import record_event


AM_QUEUE = os.getenv("AM_DELIVERY_QUEUE", "gcode.ready.for.am")
RESULT_QUEUE = os.getenv("AM_RESULT_QUEUE", "gcode.am.results")
AM_URL = os.getenv("AM_URL", "http://localhost:5002")
PINATA_GATEWAY = os.getenv("PINATA_GATEWAY", "https://gateway.pinata.cloud/ipfs")
MAX_RETRIES = int(os.getenv("EVENT_MAX_RETRIES", "3"))


def process(event):
    job_id = event["job_id"]
    claim_stage = "am_tamper" if event.get("tamper") else "am_delivery"
    if not claim_once(job_id, claim_stage):
        return
    started = time.perf_counter()
    try:
        set_job(job_id, status="am_fetching", am_started_at=time.time())
        fetch_started = time.perf_counter()
        response = requests.get(f"{PINATA_GATEWAY}/{event['file_hash']}", timeout=180)
        response.raise_for_status()
        encrypted = bytearray(response.content)
        record_event("am_event_consumer", "ipfs_fetch", "success",
                     experiment_id=event.get("experiment_id"), transaction_id=event.get("transaction_id"),
                     request_id=job_id, duration_ms=(time.perf_counter() - fetch_started) * 1000,
                     byte_count=len(encrypted))
        if event.get("tamper") and encrypted:
            encrypted[len(encrypted) // 2] ^= 1
        receive = requests.post(
            f"{AM_URL}/receive",
            files={"file": (f"{job_id}.cpabe", bytes(encrypted), "application/vnd.cpabe.bundle")},
            data={
                "data_id": event["data_id"], "sender": event.get("sender", "DT_User"),
                "transaction_id": event["transaction_id"], "file_hash": event["file_hash"],
                "owner": event["owner"], "request_id": event.get("request_id") or job_id,
                "experiment_id": event.get("experiment_id", ""),
            },
            timeout=600,
        )
        body = receive.json()
        tamper_detected = bool(event.get("tamper") and receive.status_code == 403)
        if not receive.ok and not tamper_detected:
            raise RuntimeError(f"AM receive failed ({receive.status_code}): {body}")
        outcome = "tamper_detected" if tamper_detected else "am_completed"
        final = set_job(job_id, status=outcome, terminal=True, completed_at=time.time(),
                        am_response=body, tamper_detected=tamper_detected)
        publish(RESULT_QUEUE, {"event_type": f"gcode.{outcome}", "job_id": job_id,
                               "experiment_id": event.get("experiment_id"), "result": final})
        record_event("am_event_consumer", "event_pipeline", "success",
                     experiment_id=event.get("experiment_id"), transaction_id=event.get("transaction_id"),
                     request_id=job_id, duration_ms=(time.perf_counter() - started) * 1000,
                     details={"outcome": outcome})
    except Exception as exc:
        release_claim(job_id, claim_stage)
        retrying = int(event.get("attempt", 1)) < MAX_RETRIES
        set_job(job_id, status="am_retrying" if retrying else "am_failed",
                error=str(exc), terminal=not retrying,
                **({} if retrying else {"completed_at": time.time()}))
        record_event("am_event_consumer", "event_pipeline", "failure",
                     experiment_id=event.get("experiment_id"), transaction_id=event.get("transaction_id"),
                     request_id=job_id, duration_ms=(time.perf_counter() - started) * 1000,
                     details={"error": str(exc)})
        raise


def main():
    connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
    channel = connection.channel()
    declare_queue(channel, AM_QUEUE)
    channel.basic_qos(prefetch_count=int(os.getenv("AM_WORKER_PREFETCH", "1")))

    def callback(ch, method, properties, body):
        event = json.loads(body)
        try:
            process(event)
            ch.basic_ack(method.delivery_tag)
        except Exception:
            attempt = int(event.get("attempt", 1))
            if attempt < MAX_RETRIES:
                event["attempt"] = attempt + 1
                publish(AM_QUEUE, event)
                ch.basic_ack(method.delivery_tag)
            else:
                ch.basic_nack(method.delivery_tag, requeue=False)

    channel.basic_consume(AM_QUEUE, callback, auto_ack=False)
    print(f"AM event consumer listening on {AM_QUEUE}")
    channel.start_consuming()


if __name__ == "__main__":
    main()
