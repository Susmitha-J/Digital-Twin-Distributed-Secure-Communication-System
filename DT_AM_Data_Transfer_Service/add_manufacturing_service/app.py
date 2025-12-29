import os
import json
import time
import uuid
import threading
import queue

from flask import Flask, jsonify, request, g

from comms_adapter import load_adapter
from auth_utils import require_jwt
from encryption_utils import decrypt_payload, build_wire_message

app = Flask(__name__)

BASE_DIR = os.path.dirname(__file__)
AM_COMMS_CONFIG = os.path.join(BASE_DIR, "config", "config.yaml")

# Use MQTT for now
from_dt_adapter = load_adapter(AM_COMMS_CONFIG, protocol="mqtt", direction="from_dt")
to_dt_adapter = load_adapter(AM_COMMS_CONFIG, protocol="mqtt", direction="to_dt")

job_queue = queue.Queue()


def handle_from_dt(payload: bytes):
    try:
        text = payload.decode(errors="ignore")
        msg = json.loads(text)
    except Exception as e:
        print(f"[AM_SERVICE] parse error: {e}")
        return

    if msg.get("alg") == "fernet" and "payload" in msg:
        try:
            inner = decrypt_payload(msg["payload"])
        except Exception as e:
            print("[AM_SERVICE] decrypt error:", e)
            return
    else:
        inner = msg

    msg_type = inner.get("type")
    print(f"[AM_SERVICE] received type={msg_type}: {inner}")

    if msg_type in ("command", "gcode"):
        job_queue.put(inner)
    else:
        print("[AM_SERVICE] ignoring message type:", msg_type)


def receiver_loop():
    from_dt_adapter.receive(callback=handle_from_dt)


receiver_thread = threading.Thread(target=receiver_loop, daemon=True)
receiver_thread.start()


def send_sensor_packet(machine_id: str, sensor_payload: dict):
    inner = {
        "type": "sensor",
        "id": str(uuid.uuid4()),
        "machine_id": machine_id,
        "data": sensor_payload,
        "timestamp": time.time(),
    }
    wire = build_wire_message("sensor", inner)
    result = to_dt_adapter.send(wire)
    return result
