from flask import Flask, request, jsonify
from pymongo import MongoClient
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from hashlib import sha1
from datetime import datetime
import base64
import bson
import re

app = Flask(__name__)

client = MongoClient("mongodb://localhost:27017/")
db = client.DigitalTwin
keys = db.keys
messages = db.messages

LIFETIME_SECONDS = 60

def fading_function(attr_base: str, current_time: int, base_time: int):
    return attr_base  # No integer math here since it's a hash string

def hash_attribute(attr):
    return sha1(attr.encode()).hexdigest()  # Return hex string to avoid MongoDB overflow

@app.route("/generate_key", methods=["POST"])
def generate_key():
    data = request.json
    username = data["username"]
    static_attrs = data.get("static_attributes", [])
    dynamic_attrs = data.get("dynamic_attributes", [])

    base_time = int(datetime.utcnow().timestamp())
    attributes = {}
    for attr in static_attrs:
        attributes[attr] = hash_attribute(attr)
    for attr in dynamic_attrs:
        attr_base = hash_attribute(attr)
        current = fading_function(attr_base, int(datetime.utcnow().timestamp()), base_time)
        attributes[attr] = current

    keys.replace_one({"username": username}, {
        "username": username,
        "attributes": attributes,
        "base_time": base_time
    }, upsert=True)

    return jsonify({"message": "User key generated", "attributes": attributes})

@app.route("/encrypt", methods=["POST"])
def encrypt():
    data = request.json
    policy = data["access_policy"]
    message = data["message"]

    key = get_random_bytes(16)
    cipher = AES.new(key, AES.MODE_EAX)
    ciphertext, tag = cipher.encrypt_and_digest(message.encode())

    encrypted = {
        "ciphertext": base64.b64encode(ciphertext).decode(),
        "nonce": base64.b64encode(cipher.nonce).decode(),
        "tag": base64.b64encode(tag).decode(),
        "key": base64.b64encode(key).decode(),
        "policy": policy,
        "created_at": datetime.utcnow().isoformat()  # Convert datetime to ISO string
    }
    result = messages.insert_one(encrypted)
    print(result)
    encrypted["_id"] = str(result.inserted_id)
    return jsonify({
        "message": "Encrypted",
        "data_id": str(result.inserted_id),
        "encrypted": encrypted
    })

@app.route("/decrypt", methods=["POST"])
def decrypt():
    data = request.json
    username = data["username"]
    msg_id = bson.ObjectId(data["data_id"])
    print("User requesting decryption:", username, "for message ID:", msg_id)
    
    user = keys.find_one({"username": username})
    msg = messages.find_one({"_id": msg_id})
    print("Fetched user:", user)
    if not user or not msg:
        return jsonify({"error": "User or message not found"}), 404

    now = int(datetime.utcnow().timestamp())
    user_attrs = user["attributes"]
    base_time = user["base_time"]

    # Policies are stored as expressions such as
    # "((AM and Zone1) and (level5 and DefaultPrinter))". Extract attribute
    # names rather than iterating over individual characters.
    policy_attributes = [
        token for token in re.findall(r"[A-Za-z0-9_-]+", msg["policy"])
        if token.lower() not in {"and", "or"}
    ]

    for attr in policy_attributes:
        if attr not in user_attrs:
            return jsonify({"error": f"Missing attribute: {attr}"}), 403

        if "zone" in attr or "location" in attr:
            expected = fading_function(hash_attribute(attr), now, base_time)
            if user_attrs[attr] != expected:
                return jsonify({"error": f"Attribute {attr} expired"}), 403

    key = base64.b64decode(msg["key"])
    nonce = base64.b64decode(msg["nonce"])
    tag = base64.b64decode(msg["tag"])
    ciphertext = base64.b64decode(msg["ciphertext"])

    cipher = AES.new(key, AES.MODE_EAX, nonce=nonce)
    plaintext = cipher.decrypt_and_verify(ciphertext, tag)

    return jsonify({"message": "Decrypted", "plaintext": plaintext.decode()})

if __name__ == "__main__":
    app.run(debug=True, port=5001)
