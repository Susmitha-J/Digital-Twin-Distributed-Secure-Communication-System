import datetime
import json
import os
from contextlib import contextmanager

import pika
import redis


RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
JOB_TTL_SECONDS = int(os.getenv("EVENT_JOB_TTL_SECONDS", "604800"))


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def redis_client():
    return redis.Redis.from_url(REDIS_URL, decode_responses=True)


def job_key(job_id):
    return f"gcode:job:{job_id}"


def get_job(job_id):
    value = redis_client().get(job_key(job_id))
    return json.loads(value) if value else None


def set_job(job_id, **changes):
    client = redis_client()
    current = get_job(job_id) or {"job_id": job_id, "created_at": utc_now()}
    current.update(changes)
    current["updated_at"] = utc_now()
    client.setex(job_key(job_id), JOB_TTL_SECONDS, json.dumps(current, default=str))
    return current


def claim_once(job_id, stage, ttl=86400):
    return bool(redis_client().set(f"gcode:claim:{job_id}:{stage}", utc_now(), nx=True, ex=ttl))


def release_claim(job_id, stage):
    redis_client().delete(f"gcode:claim:{job_id}:{stage}")


@contextmanager
def rabbit_channel():
    connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
    try:
        channel = connection.channel()
        channel.confirm_delivery()
        yield channel
    finally:
        if connection.is_open:
            connection.close()


def declare_queue(channel, queue_name):
    dead_queue = f"{queue_name}.dead"
    channel.queue_declare(queue=dead_queue, durable=True)
    channel.queue_declare(
        queue=queue_name,
        durable=True,
        arguments={
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": dead_queue,
        },
    )
    return dead_queue


def publish(queue_name, event):
    payload = {"schema_version": 1, "published_at": utc_now(), **event}
    with rabbit_channel() as channel:
        declare_queue(channel, queue_name)
        channel.basic_publish(
            exchange="",
            routing_key=queue_name,
            body=json.dumps(payload, default=str).encode("utf-8"),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
                message_id=str(payload.get("event_id") or payload.get("job_id") or ""),
                correlation_id=str(payload.get("job_id") or ""),
            ),
            mandatory=True,
        )
    return payload
