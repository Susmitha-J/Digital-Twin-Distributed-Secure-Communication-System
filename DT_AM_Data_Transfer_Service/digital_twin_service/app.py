# DT_Service/app.py
import os
import json
import time
import uuid
import threading

from flask import Flask, request, jsonify, g

from comms_adapter import load_adapter          # make sure PYTHONPATH includes DT_AM_Data_Transfer_Service
from iam_service.security import jwt_required           # your shared auth helper
from encryption_utils import build_wire_message
from storage_utils import (
    cpabe_encrypt_gcode,
    upload_cpabe_payload_to_pinata,
    save_gcode_metadata,
    fetch_ipfs_file,
    store_metadata_on_blockchain,
    get_gcode_metadata_by_data_id,
)
from encryption_utils import decrypt_payload

app = Flask(__name__)

BASE_DIR = os.path.dirname(__file__)
DT_COMMS_CONFIG = os.getenv(
    "DT_COMMS_CONFIG",
    os.path.join(BASE_DIR, "config", "dt_comms.yml"),
)

# ---------- Adapters (MQTT or whatever your config says) ---------- #

adapter_to_am   = load_adapter("config.yaml", direction="from_dt")
adapter_from_am = load_adapter("config.yaml", direction="to_dt")

# ---------- Background receiver for sensor data ---------- #

def _sensor_receiver_loop():
    """
    Listens on the AM->DT channel, decrypts sensor packets,
    and stores them in Mongo via store_sensor_data().
    """

    def handle(payload: bytes):
        try:
            text = payload.decode(errors="ignore")
            envelope = json.loads(text)
        except Exception as e:
            print(f"[DT_SERVICE] Failed to parse incoming payload as JSON: {e}")
            return

        # Expect Fernet envelope: { type, alg: "fernet", payload: "<token>" }
        if envelope.get("alg") == "fernet" and "payload" in envelope:
            try:
                inner = decrypt_payload(envelope["payload"])
            except Exception as e:
                print("[DT_SERVICE] Failed to decrypt payload:", e)
                return
        else:
            inner = envelope

        if inner.get("type") != "sensor":
            print(f"[DT_SERVICE] Ignoring non-sensor message type: {inner.get('type')}")
            return

        machine_id = inner.get("machine_id", "unknown")
        sensor_payload = inner.get("data", {})
        print(f"[DT_SERVICE] Sensor data from {machine_id}: {sensor_payload}")
        store_sensor_data(machine_id, sensor_payload)

    try:
        adapter_from_am.receive(callback=handle)
    except TypeError:
        # If you didn't update MQTTAdapter.receive(callback=...), fix that.
        print("[DT_SERVICE] Adapter.receive() missing callback support. "
              "Update MQTTAdapter to accept callback(payload: bytes).")
        adapter_from_am.receive()

sensor_thread = threading.Thread(target=_sensor_receiver_loop, daemon=True)
sensor_thread.start()


# ---------- Routes ---------- #

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "DT_SERVICE"})


@app.route('/upload-gcode', methods=['POST'])
@jwt_required(required_roles=['admin'], min_clearance=2)
def upload_gcode():
    token = request.headers.get("Authorization")
    if token and token.startswith("Bearer "):
        token = token[7:]
    if not token:
        return jsonify({"message": "Missing token"}), 403

    try:
        data = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
        clearance_level = int(data["clearance_level"])
        if data["role"] != "admin" or clearance_level < 2:
            return jsonify({"message": "Access denied."}), 403

        file = request.files.get('file')
        material = request.form.get('material')
        if not file:
            return jsonify({"message": "No file provided"}), 400

        original_content = file.read()
        if not original_content:
            return jsonify({"message": "Empty file"}), 400

        # Access policy (still hard-coded for now)
        access_policy = "((AM and Zone1) and (accesslevel5 and DefaultPrinter))"

        # 1) CP-ABE encrypt via external service
        encrypt_response = cpabe_encrypt_gcode(original_content, access_policy)
        cpabe_data_id = encrypt_response.get("data_id")
        if cpabe_data_id is None:
            return jsonify({"message": "CP-ABE service did not return data_id"}), 500

        # 2) Upload encrypted payload to Pinata/IPFS
        file_hash = upload_cpabe_payload_to_pinata(encrypt_response)

        # 3) Store metadata on Blockchain NOW (at upload time)
        tx_id = f"tx-{int(datetime.datetime.utcnow().timestamp())}"
        store_metadata_on_blockchain(tx_id, file_hash, data['username'])

        # 4) Save metadata (including tx_id) in Mongo
        metadata_id = save_gcode_metadata(
            filename=file.filename,
            username=data["username"],
            role=data["role"],
            clearance_level=data["clearance_level"],
            file_hash=file_hash,
            material=material,
            access_policy=access_policy,
            cpabe_data_id=cpabe_data_id,
            tx_id=tx_id,
        )

        return jsonify({
            "message": "File uploaded, encrypted, and metadata stored",
            "file_hash": file_hash,
            "data_id": cpabe_data_id,
            "tx_id": tx_id,
            "metadata_id": metadata_id,
        }), 200

    except jwt.ExpiredSignatureError:
        return jsonify({"message": "Token expired"}), 401
    except jwt.InvalidTokenError:
        return jsonify({"message": "Invalid token"}), 403
    except Exception as e:
        return jsonify({"message": f"Upload failed: {e}"}), 500

@app.route("/dt/command", methods=["POST"])
@jwt_required(roles=["admin", "engineer"], departments=["DT"])
def send_command():
    """
    Send a high-level command from DT to AM.

    JSON body:
    {
      "machine_id": "...",
      "command": "start|stop|pause|resume|...",
      "params": { ... }
    }
    """
    body = request.get_json(silent=True) or {}
    machine_id = body.get("machine_id")
    command = body.get("command")
    params = body.get("params", {})

    if not machine_id or not command:
        return jsonify({"error": "machine_id and command are required"}), 400

    inner = {
        "type": "command",
        "id": str(uuid.uuid4()),
        "machine_id": machine_id,
        "command": command,
        "params": params,
        "timestamp": time.time(),
        "issued_by": g.user.get("sub"),
    }

    wire_msg = build_wire_message("command", inner)
    result = adapter_to_am.send(wire_msg)

    return jsonify({"status": "sent_to_am", "adapter_result": result}), 202


@app.route("/dt/gcode-json", methods=["POST"])
@jwt_required(roles=["admin", "engineer"], departments=["DT"])
def send_gcode_json():
    """
    Send raw G-code content as JSON to AM.

    JSON body:
    {
      "machine_id": "...",
      "gcode": "G1 X10 Y5 ..."
    }
    """
    body = request.get_json(silent=True) or {}
    machine_id = body.get("machine_id")
    gcode = body.get("gcode")

    if not machine_id or not gcode:
        return jsonify({"error": "machine_id and gcode are required"}), 400

    inner = {
        "type": "gcode",
        "id": str(uuid.uuid4()),
        "machine_id": machine_id,
        "gcode": gcode,
        "timestamp": time.time(),
        "issued_by": g.user.get("sub"),
    }

    wire_msg = build_wire_message("gcode", inner)
    result = adapter_to_am.send(wire_msg)

    return jsonify({"status": "sent_to_am", "adapter_result": result}), 202


@app.route("/dt/visualise", methods=["POST"])
@jwt_required(roles=["admin", "engineer"], departments=["DT"])
def visualise_gcode():
    """
    Visualise or at least summarise G-code.

    JSON body:
    {
      "gcode": "G1 X10 Y5 ...",
      "options": { ... }   # optional controls for your real visualiser
    }

    Plug your actual Python visualisation logic here later.
    """
    body = request.get_json(silent=True) or {}
    gcode = body.get("gcode")
    options = body.get("options", {})

    if not gcode:
        return jsonify({"error": "gcode is required"}), 400

    lines = [line.strip() for line in gcode.splitlines() if line.strip()]
    num_lines = len(lines)
    summary = {
        "num_lines": num_lines,
        "starts_with": lines[0] if num_lines > 0 else None,
        "ends_with": lines[-1] if num_lines > 0 else None,
    }

    return jsonify({
        "status": "visualised",
        "summary": summary,
        "options_used": options,
    }), 200


@app.route("/dt/sensor-data", methods=["GET"])
@jwt_required(roles=["admin", "engineer"], departments=["DT", "AM"])
def sensor_data_info():
    """
    Simple placeholder endpoint to confirm that DT is ingesting sensor data.
    Real analytics should query MongoDB directly.
    """
    return jsonify({
        "message": "Sensor data ingestion wired. Query MongoDB SensorData for details.",
    }), 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
