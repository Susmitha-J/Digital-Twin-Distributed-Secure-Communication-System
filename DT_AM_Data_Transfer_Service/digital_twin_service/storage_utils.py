# storage_utils.py
import os
import time
import json
import datetime
import requests
from pymongo import MongoClient

# ---------- MongoDB setup ---------- #

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/DigitalTwin")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "DigitalTwin")

_mongo_client = MongoClient(MONGO_URI)
_db = _mongo_client[MONGO_DB_NAME]

gcode_files_coll = _db["GCodeFiles"]
sensor_data_coll = _db["SensorData"]

# ---------- Pinata / IPFS config ---------- #

PINATA_API_KEY = os.getenv("PINATA_API_KEY")
PINATA_API_SECRET = os.getenv("PINATA_API_SECRET")
PINATA_BASE_URL = os.getenv("PINATA_BASE_URL", "https://api.pinata.cloud")
PINATA_GATEWAY = os.getenv("PINATA_GATEWAY", "https://gateway.pinata.cloud/ipfs")

# ---------- CP-ABE encrypt service ---------- #

CPABE_ENCRYPT_URL = os.getenv("CPABE_ENCRYPT_URL", "http://localhost:5001/encrypt")

# ---------- Blockchain metadata service ---------- #

BC_METADATA_URL = os.getenv("BC_METADATA_URL", "http://localhost:3000/store_metadata")


def cpabe_encrypt_gcode(original_content: bytes, access_policy: str) -> dict:
    """
    Call external CP-ABE service to encrypt G-code.
    Returns JSON from the service, expected to contain 'data_id' and ciphertext.
    """
    resp = requests.post(
        CPABE_ENCRYPT_URL,
        json={
            "message": original_content.decode("latin1"),
            "access_policy": access_policy,
        },
    )
    if resp.status_code != 200:
        raise RuntimeError(f"CP-ABE encryption failed: {resp.status_code} {resp.text}")
    return resp.json()


def upload_cpabe_payload_to_pinata(encrypted_payload: dict) -> str:
    """
    Upload CP-ABE encrypted payload (JSON) to Pinata/IPFS as a file.
    Returns IpfsHash.
    """
    if not PINATA_API_KEY or not PINATA_API_SECRET:
        raise RuntimeError("PINATA_API_KEY or PINATA_API_SECRET not set")

    headers = {
        "pinata_api_key": PINATA_API_KEY,
        "pinata_secret_api_key": PINATA_API_SECRET,
    }

    encrypted_file_content = json.dumps(encrypted_payload).encode("utf-8")
    files = {
        "file": ("encrypted_file.gcode", encrypted_file_content),
    }

    resp = requests.post(
        f"{PINATA_BASE_URL}/pinning/pinFileToIPFS",
        files=files,
        headers=headers,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Failed to upload file to Pinata: {resp.status_code} {resp.text}")

    data = resp.json()
    return data["IpfsHash"]


def store_metadata_on_blockchain(transaction_id: str, file_hash: str, owner: str) -> dict:
    """
    Store metadata (tx_id, file_hash, owner) on blockchain service.
    Returns response JSON.
    """
    payload = {
        "transactionID": transaction_id,
        "fileHash": file_hash,
        "owner": owner,
    }
    resp = requests.post(BC_METADATA_URL, json=payload)
    if resp.status_code != 200:
        raise RuntimeError(f"Error storing metadata on blockchain: {resp.status_code} {resp.text}")
    return resp.json()


def save_gcode_metadata(
    filename: str,
    username: str,
    role: str,
    clearance_level,
    file_hash: str,
    material: str,
    access_policy: str,
    cpabe_data_id,
    tx_id: str,
) -> str:
    """
    Store G-code metadata in MongoDB (GCodeFiles).
    Includes tx_id from blockchain stored at upload time.
    """
    doc = {
        "filename": filename,
        "user": username,
        "file_hash": file_hash,
        "role": role,
        "clearance_level": clearance_level,
        "upload_date": datetime.datetime.utcnow(),
        "cpabe_data_id": str(cpabe_data_id),
        "material": material,
        "tx_id": tx_id,
        "manufacturing_metadata": {
            "material": material,
            "uploaded_by": username,
            "upload_time": datetime.datetime.utcnow().isoformat(),
            "original_filename": filename,
            "access_policy": access_policy,
        },
    }
    res = gcode_files_coll.insert_one(doc)
    return str(res.inserted_id)


def fetch_ipfs_file(file_hash: str) -> bytes:
    """
    Fetch encrypted file bytes from IPFS/Pinata using IpfsHash.
    """
    url = f"{PINATA_GATEWAY}/{file_hash}"
    resp = requests.get(url)
    if resp.status_code != 200:
        raise RuntimeError(f"Failed to fetch file from IPFS: {resp.status_code} {resp.text}")
    return resp.content


def get_gcode_metadata_by_data_id(data_id: str) -> dict | None:
    """
    Lookup G-code metadata document by cpabe_data_id.
    """
    doc = gcode_files_coll.find_one({"cpabe_data_id": str(data_id)})
    if not doc:
        return None
    doc["_id"] = str(doc["_id"])
    return doc


def store_sensor_data(machine_id: str, payload: dict):
    """
    Store sensor data payload in MongoDB.
    This is for DT receiving sensor packets from AM.
    """
    doc = {
        "machine_id": machine_id,
        "payload": payload,
        "timestamp": time.time(),
    }
    sensor_data_coll.insert_one(doc)
