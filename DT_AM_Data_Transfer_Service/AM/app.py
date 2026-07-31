
from flask import Flask, request, jsonify
import os
import requests
import hashlib
import json
import datetime
import time
from werkzeug.utils import secure_filename
from comms_adapter import load_adapter
from observability import record_event

app = Flask(__name__)
ENCRYPTED_DIR = "received_files/encrypted"
DECRYPTED_DIR = "received_files/decrypted"
os.makedirs(ENCRYPTED_DIR, exist_ok=True)
os.makedirs(DECRYPTED_DIR, exist_ok=True)

RECEIVER_USERNAME = "AM_User"

CRYPTO_SERVICE_URL = "http://localhost:5001/decrypt"
BUNDLE_DECRYPT_URL = os.getenv("BUNDLE_DECRYPT_URL", "http://localhost:5001/decrypt_bundle")
BC_QUERY_URL = os.getenv(
    "BC_QUERY_URL", "http://localhost:3000/query_metadata/{transaction_id}"
)
PINATA_GATEWAY = os.getenv("PINATA_GATEWAY", "https://gateway.pinata.cloud/ipfs")
def verify_with_blockchain(transaction_id, expected_file_hash, expected_owner,
                           received_bytes):
    if not transaction_id or not expected_file_hash or not expected_owner:
        raise ValueError("transaction_id, file_hash and owner are required for AM verification")

    query_url = BC_QUERY_URL.format(
        transaction_id=requests.utils.quote(transaction_id, safe="")
    )
    chain_response = requests.get(query_url, timeout=30)
    chain_response.raise_for_status()
    chain_body = chain_response.json()
    metadata = chain_body.get("metadata", {})

    expected = {
        "transactionID": transaction_id,
        "fileHash": expected_file_hash,
        "owner": expected_owner,
    }
    matches = all(metadata.get(key) == value for key, value in expected.items())
    if not matches:
        raise ValueError(f"blockchain metadata mismatch: expected={expected}, actual={metadata}")

    # Fetch using the CID read from Fabric. This makes Fabric, rather than the
    # backend request, the source of the encrypted object identity.
    cid = metadata["fileHash"]
    ipfs_response = requests.get(f"{PINATA_GATEWAY}/{cid}", timeout=120)
    ipfs_response.raise_for_status()
    on_chain_bytes = ipfs_response.content
    received_sha256 = hashlib.sha256(received_bytes).hexdigest()
    ipfs_sha256 = hashlib.sha256(on_chain_bytes).hexdigest()
    content_matches = received_sha256 == ipfs_sha256
    if not content_matches:
        raise ValueError("received encrypted bundle does not match the on-chain IPFS object")

    audit = {
        "event": "am_blockchain_verified",
        "verified": True,
        "transaction_id": transaction_id,
        "file_hash": cid,
        "owner": metadata["owner"],
        "fabric_timestamp": metadata.get("timestamp"),
        "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "encrypted_sha256": ipfs_sha256,
        "fabric_endpoint": query_url,
    }
    print("[AM_BLOCKCHAIN_AUDIT] " + json.dumps(audit, sort_keys=True))
    return audit, on_chain_bytes

def my_callback(payload):
    try:
        import json
        data = json.loads(payload.decode(errors='ignore'))
        print("Received JSON Successfully:", data)
    except Exception:
        print("Received raw:", payload)

adapter = load_adapter(os.path.join(os.path.dirname(__file__), "config.yaml"))
# adapter.receive(my_callback)  # This starts the CoAP server that waits for incoming messages

@app.route("/receive", methods=["POST"])
def receive_file():
    if 'file' not in request.files or 'data_id' not in request.form:
        return jsonify({"error": "Missing file or data_id"}), 400

    file = request.files['file']
    data_id = request.form['data_id']
    sender = request.form.get('sender', 'unknown')
    transaction_id = request.form.get('transaction_id')
    file_hash = request.form.get('file_hash')
    owner = request.form.get('owner')
    request_id = request.form.get('request_id')
    experiment_id = request.form.get('experiment_id')
    receive_started = time.perf_counter()

    filename = secure_filename(f"{data_id}.gcode.enc")
    encrypted_path = os.path.join(ENCRYPTED_DIR, filename)
    file.save(encrypted_path)

    blockchain_audit = None
    if data_id.startswith("bundle:"):
        try:
            verify_started = time.perf_counter()
            with open(encrypted_path, "rb") as encrypted_stream:
                received_bytes = encrypted_stream.read()
            blockchain_audit, verified_bytes = verify_with_blockchain(
                transaction_id, file_hash, owner, received_bytes
            )
            with open(encrypted_path, "wb") as encrypted_stream:
                encrypted_stream.write(verified_bytes)
            record_event("am", "blockchain_ipfs_verify", "success",
                         experiment_id=experiment_id, transaction_id=transaction_id,
                         request_id=request_id,
                         duration_ms=(time.perf_counter() - verify_started) * 1000,
                         byte_count=len(verified_bytes), details=blockchain_audit)
        except Exception as exc:
            failure = {
                "event": "am_blockchain_verification_failed",
                "verified": False,
                "transaction_id": transaction_id,
                "file_hash": file_hash,
                "owner": owner,
                "error": str(exc),
                "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            }
            print("[AM_BLOCKCHAIN_AUDIT] " + json.dumps(failure, sort_keys=True))
            record_event("am", "blockchain_ipfs_verify", "failure",
                         experiment_id=experiment_id, transaction_id=transaction_id,
                         request_id=request_id,
                         duration_ms=(time.perf_counter() - verify_started) * 1000,
                         details={"error": str(exc)})
            return jsonify({"error": "Blockchain verification failed", "details": failure}), 403

    if data_id.startswith("bundle:"):
        decrypt_started = time.perf_counter()
        with open(encrypted_path, "rb") as encrypted_stream:
            response = requests.post(
                BUNDLE_DECRYPT_URL,
                files={"file": (filename, encrypted_stream, "application/vnd.cpabe.bundle")},
                data={"username": RECEIVER_USERNAME},
                timeout=300,
            )
        record_event("am", "cpabe_decrypt", "success" if response.ok else "failure",
                     experiment_id=experiment_id, transaction_id=transaction_id,
                     request_id=request_id,
                     duration_ms=(time.perf_counter() - decrypt_started) * 1000,
                     byte_count=os.path.getsize(encrypted_path),
                     details={"http_status": response.status_code})
    else:
        response = requests.post(CRYPTO_SERVICE_URL, json={
            "username": RECEIVER_USERNAME,
            "data_id": data_id
        }, timeout=300)

    if response.status_code != 200:
        return jsonify({"error": "Decryption failed", "details": response.json()}), 403

    if data_id.startswith("bundle:"):
        plaintext = response.content.decode("utf-8")
    else:
        body = response.json()
        plaintext = body.get("plaintext") or body.get("decrypted_text")
    decrypted_filename = filename.replace('.gcode.enc', '.gcode')
    decrypted_path = os.path.join(DECRYPTED_DIR, decrypted_filename)

    with open(decrypted_path, 'w') as f:
        f.write(plaintext)

    record_event("am", "receive_total", "success",
                 experiment_id=experiment_id, transaction_id=transaction_id,
                 request_id=request_id,
                 duration_ms=(time.perf_counter() - receive_started) * 1000,
                 byte_count=os.path.getsize(encrypted_path),
                 details={"decrypted_file": decrypted_filename})

    return jsonify({
        "message": "File received and decrypted",
        "decrypted_file": decrypted_filename,
        "sender": sender,
        "blockchain_verification": blockchain_audit,
        "transaction_id": transaction_id,
        "request_id": request_id,
    }), 200

if __name__ == "__main__":
    app.run(
        port=5002,
        debug=os.getenv("FLASK_DEBUG", "false").lower() in {"1", "true", "yes"},
    )

