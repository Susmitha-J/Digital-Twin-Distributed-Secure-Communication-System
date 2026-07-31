from flask import Flask, request, jsonify
from flask_pymongo import PyMongo
from flask_cors import CORS
import bcrypt
import jwt
import datetime
import os
from dotenv import load_dotenv
import json
import hashlib
import uuid
import time
import requests
from pathlib import Path
from comms_adapter import load_adapter
from iam_service.security import jwt_required
from observability import record_event, experiment_summary
from eventing import get_job, publish, set_job

load_dotenv()

app = Flask(__name__)
CORS(app)

app.config["MONGO_URI"] = "mongodb://localhost:27017/DigitalTwin"
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "fallback-secret")
app.config["JWT_ALGORITHM"] = os.getenv("JWT_ALGORITHM", "HS256")
app.config["JWT_EXP_HOURS"] = int(os.getenv("JWT_EXP_HOURS", "2"))

mongo = PyMongo(app)
users = mongo.db.users
gcode_files = mongo.db.GCodeFiles
blockchain_audit = mongo.db.BlockchainAudit

PINATA_API_KEY = os.getenv("PINATA_API_KEY")
PINATA_API_SECRET = os.getenv("PINATA_API_SECRET")
PINATA_BASE_URL = "https://api.pinata.cloud"
CPABE_SERVICE_URL = os.getenv("CPABE_SERVICE_URL", "http://localhost:5001")
CPABE_BUNDLE_FLOW = os.getenv("CPABE_BUNDLE_FLOW", "true").lower() in ("1", "true", "yes")
BC_METADATA_URL = os.getenv("BC_METADATA_URL", "http://localhost:3000/store_metadata")
BC_VERIFY_URL = os.getenv(
    "BC_VERIFY_URL",
    "http://localhost:3000/query_metadata/{transaction_id}",
)
ANOMALY_SERVICE_URL = os.getenv("ANOMALY_SERVICE_URL", "http://localhost:5004/analyze")
ANOMALY_REQUIRED = os.getenv("ANOMALY_REQUIRED", "false").lower() in ("1", "true", "yes")
EVENT_STAGING_DIR = Path(os.getenv(
    "EVENT_STAGING_DIR", Path(__file__).resolve().parents[1] / "event_staging"
))
ANALYSIS_QUEUE = os.getenv("DT_ANALYSIS_QUEUE", "gcode.analysis.requested")
AM_QUEUE = os.getenv("AM_DELIVERY_QUEUE", "gcode.ready.for.am")
EVENT_STAGING_DIR.mkdir(parents=True, exist_ok=True)


def analyze_gcode_before_upload(filename, content, request_id, experiment_id=None):
    started = time.perf_counter()
    try:
        response = requests.post(
            ANOMALY_SERVICE_URL,
            files={"file": (filename, content, "text/x-gcode")},
            data={"request_id": request_id},
            timeout=300,
        )
        body = response.json()
        if response.status_code != 200:
            if ANOMALY_REQUIRED:
                raise RuntimeError(f"anomaly service returned {response.status_code}: {body}")
            result = {"status": "skipped", "required": False, "reason": body}
        else:
            result = {"status": "completed", **body}
        print("[DT_ANOMALY_AUDIT] " + json.dumps({
            "event": "pre_encryption_gcode_analysis",
            "request_id": request_id,
            **result,
        }, default=str, sort_keys=True))
        record_event("backend", "anomaly_analysis", "success" if response.status_code == 200 else "skipped",
                     experiment_id=experiment_id, request_id=request_id,
                     duration_ms=(time.perf_counter() - started) * 1000,
                     byte_count=len(content), details={"anomalous": result.get("anomalous")})
        return result
    except Exception as exc:
        if ANOMALY_REQUIRED:
            raise
        result = {"status": "skipped", "required": False, "reason": str(exc)}
        print("[DT_ANOMALY_AUDIT] " + json.dumps({
            "event": "pre_encryption_gcode_analysis_unavailable",
            "request_id": request_id,
            **result,
        }, default=str, sort_keys=True))
        record_event("backend", "anomaly_analysis", "failure" if ANOMALY_REQUIRED else "skipped",
                     experiment_id=experiment_id, request_id=request_id,
                     duration_ms=(time.perf_counter() - started) * 1000,
                     byte_count=len(content), details={"error": str(exc)})
        return result


# Load adapter (http/mqtt/etc.)
adapter = load_adapter(os.path.join(os.path.dirname(__file__), "config.yaml"))

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")
    role = data.get("role")
    department = data.get("department")
    clearance_level = data.get("clearance_level")

    if users.find_one({"username": username}):
        return jsonify({"message": "User already exists"}), 400

    hashed_pw = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

    users.insert_one({
        "username": username,
        "password": hashed_pw,
        "role": role,
        "department": department,
        "clearance_level": clearance_level
    })

    return jsonify({"message": "User registered successfully"}), 201

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")

    user = users.find_one({"username": username})
    if not user:
        return jsonify({"message": "Invalid username or Password"}), 401

    if bcrypt.checkpw(password.encode('utf-8'), user['password']):
        token = jwt.encode({
            "username": username,
            "role": user["role"],
            "department": user["department"],
            "clearance_level": user["clearance_level"],
            "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=2)
        }, app.config["SECRET_KEY"], algorithm="HS256")

        return jsonify({
            "message": "Login successful",
            "token": token,
            "attributes": {
                "role": user["role"],
                "department": user["department"],
                "clearance_level": user["clearance_level"]
            }
        }), 200
    else:
        return jsonify({"message": "Invalid Username or password"}), 401
    
@app.route('/gcodes', methods=['GET'])
@jwt_required()
def get_gcode_files():
    token = request.headers.get("Authorization")
    if token and token.startswith("Bearer "):
        token = token[7:]
    else:
        return jsonify({"message": "Missing or invalid token"}), 403

    try:
        data = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])

        # Optional: limit data based on role or clearance if needed
        files_cursor = gcode_files.find(
            {}, {"_id": 0, "anomaly_analysis.layers": 0}
        ).sort("upload_date", -1)
        files = list(files_cursor)

        return jsonify({"gcodes": files}), 200

    except jwt.ExpiredSignatureError:
        return jsonify({"message": "Token expired"}), 401
    except jwt.InvalidTokenError:
        return jsonify({"message": "Invalid token"}), 403
    
@app.route('/receive', methods=['post'])
@jwt_required()
def receive_data():
    payload = request.get_json()
    try:
        data = json.loads(payload.decode(errors='ignore'))
        print("Received JSON Successfully:", data)
        for record in data.get("records", []):
            print("Record:", record)

    except Exception:
        print("Received raw:", payload)
    return jsonify({"message": "Data received"}), 200


@app.route('/upload-gcode', methods=['POST'])
@jwt_required(required_roles=['admin'], min_clearance=2)
def upload_gcode():
    token = request.headers.get("Authorization")
    if token and token.startswith("Bearer "):
        token = token[7:]
    if not token:
        return jsonify({"message": "Missing token"}), 403
    try:
        upload_started = time.perf_counter()
        experiment_id = request.headers.get("X-Experiment-ID") or request.form.get("experiment_id")
        stage = "authentication"
        data = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
        clearance_level = int(data["clearance_level"])
        if data["role"] != "admin" or clearance_level < 2:
            return jsonify({"message": "Access denied."}), 403

        file = request.files['file']
        material = request.form.get('material') 
        if not file:
            return jsonify({"message": "No file provided"}), 400

        original_content = file.read()
        request_id = str(uuid.uuid4())

        stage = "anomaly_analysis"
        anomaly_analysis = analyze_gcode_before_upload(
            file.filename, original_content, request_id, experiment_id
        )
        if anomaly_analysis.get("anomalous"):
            gcode_files.insert_one({
                "filename": file.filename,
                "user": data["username"],
                "role": data["role"],
                "clearance_level": data["clearance_level"],
                "material": material,
                "upload_date": datetime.datetime.now(datetime.timezone.utc),
                "status": "rejected_malicious",
                "anomaly_analysis": anomaly_analysis,
                "analysis_request_id": request_id,
                "analysis_logged_at": datetime.datetime.now(datetime.timezone.utc),
                "payload_stored": False,
            })
            return jsonify({
                "message": "G-code rejected because anomalies were detected",
                "stage": stage,
                "request_id": request_id,
                "anomaly_analysis": anomaly_analysis,
            }), 422

        if not PINATA_API_KEY or not PINATA_API_SECRET:
            return jsonify({
                "message": "Upload configuration is incomplete",
                "stage": "pinata_configuration",
                "error": "PINATA_API_KEY and PINATA_API_SECRET must be set before starting the backend",
            }), 500

        # STEP: Generate CP-ABE access policy. "For now we are using this attributes instead of taking from Token"
        access_policy = "((AM and Zone1) and (accesslevel5 and DefaultPrinter))"

        # Encrypt either as a self-contained binary bundle (IPFS flow) or by
        # using the original database-backed JSON API.
        stage = "cpabe_encryption"
        if CPABE_BUNDLE_FLOW:
            stage_started = time.perf_counter()
            encrypt_response = requests.post(
                f"{CPABE_SERVICE_URL}/encrypt_bundle",
                files={"file": (file.filename, original_content, "application/octet-stream")},
                data={"policy": access_policy, "filename": file.filename},
                timeout=300,
            )
            record_event("backend", "cpabe_encrypt", "success" if encrypt_response.ok else "failure",
                         experiment_id=experiment_id, request_id=request_id,
                         duration_ms=(time.perf_counter() - stage_started) * 1000,
                         byte_count=len(original_content), details={"http_status": encrypt_response.status_code})
        else:
            encrypt_response = requests.post(
                f"{CPABE_SERVICE_URL}/encrypt",
                json={"message": original_content.decode('latin1'), "access_policy": access_policy},
                timeout=300,
            )

        if encrypt_response.status_code != 200:
            return jsonify({
                "message": "CP-ABE encryption failed",
                "stage": stage,
                "error": encrypt_response.text,
            }), 502

        if CPABE_BUNDLE_FLOW:
            encrypted_file_content = encrypt_response.content
            cpabe_data_id = "bundle:" + hashlib.sha256(encrypted_file_content).hexdigest()
        else:
            cpabe_data_id = encrypt_response.json()["data_id"]

        headers = {
            'pinata_api_key': PINATA_API_KEY,
            'pinata_secret_api_key': PINATA_API_SECRET
        }
        
        if not CPABE_BUNDLE_FLOW:
            encrypted_payload = encrypt_response.json()
            encrypted_file_content = json.dumps(encrypted_payload).encode('utf-8')

        files = {
            'file': ('encrypted_file.gcode', encrypted_file_content)
        }

        stage = "pinata_upload"
        stage_started = time.perf_counter()
        response = requests.post(
            f"{PINATA_BASE_URL}/pinning/pinFileToIPFS",
            files=files,
            headers=headers,
            timeout=120,
        )
        record_event("backend", "ipfs_upload", "success" if response.ok else "failure",
                     experiment_id=experiment_id, request_id=request_id,
                     duration_ms=(time.perf_counter() - stage_started) * 1000,
                     byte_count=len(encrypted_file_content), details={"http_status": response.status_code})
        if response.status_code == 200:
            pinata_response = response.json()
            file_hash = pinata_response['IpfsHash']

            tx_id = str(uuid.uuid4())
            stage = "fabric_store"
            stage_started = time.perf_counter()
            blockchain_result = store_metadata_on_blockchain(tx_id, file_hash, data['username'])
            record_event("backend", "fabric_store", "success",
                         experiment_id=experiment_id, transaction_id=tx_id, request_id=request_id,
                         duration_ms=(time.perf_counter() - stage_started) * 1000,
                         details={"file_hash": file_hash})

            metadata = {
                    "filename": file.filename,
                    "user": data["username"],
                    "file_hash": file_hash,
                    "role": data["role"],
                    "clearance_level": data["clearance_level"],
                    "upload_date": datetime.datetime.utcnow(),
                    "cpabe_data_id": cpabe_data_id,
                    "tx_id": tx_id,
                    "encryption_format": "cpabe-bundle-v1" if CPABE_BUNDLE_FLOW else "legacy-json",
                    "anomaly_analysis": anomaly_analysis,
                    "analysis_request_id": request_id,
                    "analysis_logged_at": datetime.datetime.now(datetime.timezone.utc),
                    "material": material,
                    "manufacturing_metadata": {
                        "material": material,
                        "uploaded_by": data["username"],
                        "upload_time": datetime.datetime.utcnow().isoformat(),
                        "original_filename": file.filename,
                        "access_policy": access_policy
                    }
                }
            gcode_files.insert_one(metadata)
            record_event("backend", "upload_total", "success",
                         experiment_id=experiment_id, transaction_id=tx_id, request_id=request_id,
                         duration_ms=(time.perf_counter() - upload_started) * 1000,
                         byte_count=len(original_content), details={"filename": file.filename})

            return jsonify({
                "message": "File encrypted, pinned to IPFS, and metadata stored on blockchain",
                "file_hash": file_hash,
                "data_id": cpabe_data_id,
                "tx_id": tx_id,
                "blockchain": blockchain_result,
                "anomaly_analysis": anomaly_analysis,
                "request_id": request_id,
            }), 200
        else:
            return jsonify({"message": "Failed to upload file to Pinata", "error": response.text}), 500

    except jwt.ExpiredSignatureError:
        return jsonify({"message": "Token expired"}), 401
    except jwt.InvalidTokenError:
        return jsonify({"message": "Invalid token"}), 403
    except Exception as exc:
        app.logger.exception("G-code upload failed during %s", stage)
        record_event("backend", "upload_total", "failure",
                     experiment_id=locals().get("experiment_id"), request_id=locals().get("request_id"),
                     duration_ms=(time.perf_counter() - locals().get("upload_started", time.perf_counter())) * 1000,
                     details={"stage": stage, "error": str(exc)})
        return jsonify({
            "message": "G-code upload failed",
            "stage": stage,
            "error": str(exc),
        }), 500


@app.route('/events/gcodes', methods=['POST'])
@jwt_required(required_roles=['admin'], min_clearance=2)
def enqueue_gcode():
    """Stage a G-code and return immediately; processing continues through RabbitMQ."""
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "file is required"}), 400
    if Path(uploaded.filename).suffix.lower() not in {".gcode", ".gco"}:
        return jsonify({"error": "only G-code files are accepted"}), 400

    job_id = str(uuid.uuid4())
    request_id = str(uuid.uuid4())
    experiment_id = request.headers.get("X-Experiment-ID") or request.form.get("experiment_id")
    safe_name = f"{job_id}.gcode"
    staged_path = EVENT_STAGING_DIR / safe_name
    uploaded.save(staged_path)
    state = set_job(
        job_id,
        status="queued_for_analysis",
        terminal=False,
        request_id=request_id,
        experiment_id=experiment_id,
        filename=uploaded.filename,
        byte_count=staged_path.stat().st_size,
        submitted_at=time.time(),
    )
    try:
        publish(ANALYSIS_QUEUE, {
            "event_id": str(uuid.uuid4()),
            "event_type": "gcode.analysis.requested",
            "job_id": job_id,
            "request_id": request_id,
            "experiment_id": experiment_id,
            "filename": uploaded.filename,
            "staged_path": str(staged_path.resolve()),
            "material": request.form.get("material", "PLA"),
            "attempt": 1,
        })
    except Exception:
        staged_path.unlink(missing_ok=True)
        set_job(job_id, status="queue_publish_failed", terminal=True, completed_at=time.time())
        raise
    record_event("backend", "event_enqueue", "success", experiment_id=experiment_id,
                 request_id=job_id, byte_count=state["byte_count"],
                 details={"queue": ANALYSIS_QUEUE, "filename": uploaded.filename})
    return jsonify(state), 202


@app.route('/events/jobs/<job_id>', methods=['GET'])
@jwt_required(required_roles=['admin'])
def event_job_status(job_id):
    state = get_job(job_id)
    return (jsonify(state), 200) if state else (jsonify({"error": "job not found"}), 404)


@app.route('/events/jobs/<job_id>/tamper', methods=['POST'])
@jwt_required(required_roles=['admin'], min_clearance=2)
def enqueue_tamper(job_id):
    source = get_job(job_id)
    required = ("transaction_id", "file_hash", "data_id")
    if not source or any(not source.get(key) for key in required):
        return jsonify({"error": "the source job has no deliverable encrypted object"}), 409
    tamper_job_id = str(uuid.uuid4())
    state = set_job(
        tamper_job_id,
        status="queued_tamper_test",
        terminal=False,
        experiment_id=source.get("experiment_id"),
        source_job_id=job_id,
        submitted_at=time.time(),
    )
    publish(AM_QUEUE, {
        "event_id": str(uuid.uuid4()), "event_type": "gcode.tamper.test",
        "job_id": tamper_job_id, "request_id": str(uuid.uuid4()),
        "experiment_id": source.get("experiment_id"), "filename": source.get("filename"),
        "sender": source.get("owner", "DT_User"), "owner": source.get("owner", "DT_User"),
        "attempt": 1, "tamper": True,
        **{key: source[key] for key in required},
    })
    return jsonify(state), 202


@app.route('/gcodes/<path:filename>/analysis', methods=['GET'])
@jwt_required()
def get_gcode_analysis(filename):
    document = gcode_files.find_one(
        {"filename": filename}, sort=[("upload_date", -1)]
    )
    if not document:
        return jsonify({"message": "G-code file not found"}), 404
    analysis = document.get("anomaly_analysis")
    if not analysis:
        return jsonify({
            "filename": filename,
            "status": "not_analyzed",
            "message": "No anomaly analysis is stored for this upload",
        }), 404
    return jsonify({
        "filename": filename,
        "transaction_id": document.get("tx_id"),
        "request_id": document.get("analysis_request_id"),
        "file_hash": document.get("file_hash"),
        "material": document.get("material"),
        "uploaded_by": document.get("user"),
        "upload_date": document.get("upload_date"),
        "analysis": analysis,
    }), 200

def store_metadata_on_blockchain(transaction_id, file_hash, owner):
    payload = {
        "transactionID": transaction_id,
        "fileHash": file_hash,
        "owner": owner
    }
    try:
        response = requests.post(BC_METADATA_URL, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json()
        print("Metadata stored successfully:", result)
        write_blockchain_audit(
            event="store_acknowledged",
            transaction_id=transaction_id,
            file_hash=file_hash,
            owner=owner,
            verified=True,
            details={"endpoint": BC_METADATA_URL, "response": result},
        )
        return result
    except requests.exceptions.HTTPError as err:
        raise RuntimeError(f"Error storing metadata: {err.response.text}") from err
    except Exception as e:
        raise RuntimeError(f"Error storing metadata: {e}") from e


def write_blockchain_audit(event, transaction_id, file_hash, owner,
                           verified, details=None):
    record = {
        "event": event,
        "transaction_id": transaction_id,
        "file_hash": file_hash,
        "owner": owner,
        "verified": bool(verified),
        "timestamp": datetime.datetime.now(datetime.timezone.utc),
        "details": details or {},
    }
    blockchain_audit.insert_one(record.copy())
    printable = {**record, "timestamp": record["timestamp"].isoformat()}
    printable.pop("_id", None)
    print("[BLOCKCHAIN_AUDIT] " + json.dumps(printable, default=str, sort_keys=True))
    return printable


def verify_blockchain_metadata(transaction_id, file_hash, owner):
    expected = {
        "transactionID": transaction_id,
        "fileHash": file_hash,
        "owner": owner,
    }
    verify_url = BC_VERIFY_URL.format(
        transaction_id=requests.utils.quote(transaction_id, safe="")
    )
    response = requests.get(verify_url, timeout=30)
    response.raise_for_status()
    actual = response.json()
    source = actual.get("metadata", actual.get("data", actual))
    matches = all(source.get(key) == value for key, value in expected.items())
    audit = write_blockchain_audit(
        event="readback_verified" if matches else "readback_mismatch",
        transaction_id=transaction_id,
        file_hash=file_hash,
        owner=owner,
        verified=matches,
        details={"endpoint": verify_url, "expected": expected, "actual": actual},
    )
    if not matches:
        raise RuntimeError("Blockchain metadata read-back did not match local metadata")
    return audit


@app.route('/store-metadata-bc', methods=['POST'])
@jwt_required()
def store_metadata_route():
    body = request.get_json(silent=True) or {}
    required = ("transactionID", "fileHash", "owner")
    if any(not body.get(name) for name in required):
        return jsonify({"error": "transactionID, fileHash and owner are required"}), 400
    return jsonify(store_metadata_on_blockchain(
        body["transactionID"], body["fileHash"], body["owner"]
    )), 200


@app.route('/blockchain-audit', methods=['GET'])
@jwt_required(required_roles=['admin'])
def get_blockchain_audit():
    limit = min(max(int(request.args.get("limit", 100)), 1), 500)
    records = list(blockchain_audit.find({}, {"_id": 0}).sort("timestamp", -1).limit(limit))
    return jsonify({"audit": records}), 200


@app.route('/send-gcode', methods=['POST'])
@jwt_required(required_roles=['admin'], min_clearance=2)
def send_gcode():
    token = request.headers.get("Authorization", "")[7:]
    try:
        send_started = time.perf_counter()
        experiment_id = request.headers.get("X-Experiment-ID")
        data = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
        if data["role"] != "admin" or int(data["clearance_level"]) < 2:
            return jsonify({"message": "Access denied"}), 403
        print("User data logged in :", data)

        file_name = request.json.get("file_name")
        # A filename may have legacy and bundle uploads; always send the newest.
        gcode_metadata = gcode_files.find_one(
            {"filename": file_name}, sort=[("upload_date", -1)]
        )
        if not gcode_metadata:
            return jsonify({"message": "File not found"}), 404
        if gcode_metadata.get("status") == "rejected_malicious":
            return jsonify({
                "message": "G-code was rejected by anomaly analysis and cannot be sent",
                "anomaly_analysis": gcode_metadata.get("anomaly_analysis"),
            }), 422

        file_hash = gcode_metadata['file_hash']
        stage_started = time.perf_counter()
        ipfs_response = requests.get(f"https://gateway.pinata.cloud/ipfs/{file_hash}", timeout=120)
        ipfs_response.raise_for_status()
        ipfs_file = ipfs_response.content
        record_event("backend", "ipfs_fetch", "success", experiment_id=experiment_id,
                     transaction_id=gcode_metadata.get("tx_id"),
                     duration_ms=(time.perf_counter() - stage_started) * 1000,
                     byte_count=len(ipfs_file), details={"file_hash": file_hash})
        print(f"Fetched file from IPFS with hash: {file_hash}")

        # New uploads already store their metadata on-chain at upload time.
        # Preserve legacy behavior only for older Mongo records.
        if not gcode_metadata.get("tx_id"):
            tx_id = str(uuid.uuid4())
            store_metadata_on_blockchain(tx_id, file_hash, data['username'])
            print(f"Stored legacy metadata on Blockchain with transaction ID: {tx_id}")

        tx_id = gcode_metadata.get("tx_id", tx_id if 'tx_id' in locals() else None)
        
        # send to AM subsystem
        payload = {
            "file": ipfs_file,
            "data_id": str(gcode_metadata['cpabe_data_id']),
            "sender": data['username'],
            "transaction_id": tx_id,
            "file_hash": file_hash,
            "owner": gcode_metadata.get("user", data['username']),
            "request_id": str(uuid.uuid4()),
            "experiment_id": experiment_id,
        }

        adapter_response = adapter.send(payload)
        print(f"Adapter send response: {adapter_response}")
        status = adapter_response.pop("_http_status", 200)
        record_event("backend", "send_total", "success" if status < 400 else "failure",
                     experiment_id=experiment_id, transaction_id=tx_id,
                     request_id=payload["request_id"],
                     duration_ms=(time.perf_counter() - send_started) * 1000,
                     byte_count=len(ipfs_file), details={"am_http_status": status})
        return jsonify(adapter_response), status
    
    except Exception as e:
        record_event("backend", "send_total", "failure",
                     experiment_id=locals().get("experiment_id"),
                     transaction_id=locals().get("tx_id"),
                     duration_ms=(time.perf_counter() - locals().get("send_started", time.perf_counter())) * 1000,
                     details={"error": str(e)})
        return jsonify({"message": str(e)}), 500


@app.route('/experiments/<experiment_id>/summary', methods=['GET'])
@jwt_required(required_roles=['admin'])
def get_experiment_summary(experiment_id):
    return jsonify(experiment_summary(experiment_id)), 200


if __name__ == "__main__":
    app.run(
        host="0.0.0.0", port=5000,
        debug=os.getenv("FLASK_DEBUG", "false").lower() in {"1", "true", "yes"},
    )


