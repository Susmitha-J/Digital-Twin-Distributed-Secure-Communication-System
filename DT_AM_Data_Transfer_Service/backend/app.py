from flask import Flask, request, jsonify
from flask_pymongo import PyMongo
from flask_cors import CORS
import bcrypt
import jwt
import datetime
import os
from dotenv import load_dotenv
import json
from cryptography.fernet import Fernet
import ipfshttpclient
import requests
from comms_adapter import load_adapter
from iam_service.security import jwt_required

load_dotenv()

app = Flask(__name__)
CORS(app)

app.config["MONGO_URI"] = "mongodb://localhost:27017/DigitalTwin"
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "fallback-secret")

mongo = PyMongo(app)
users = mongo.db.users
gcode_files = mongo.db.GCodeFiles

PINATA_API_KEY = os.getenv("PINATA_API_KEY")
PINATA_API_SECRET = os.getenv("PINATA_API_SECRET")
PINATA_BASE_URL = "https://api.pinata.cloud"


cipher_suite = Fernet(Fernet.generate_key())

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
        files_cursor = gcode_files.find({}, {"_id": 0})  # Exclude MongoDB _id field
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
        data = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
        clearance_level = int(data["clearance_level"])
        if data["role"] != "admin" or clearance_level < 2:
            return jsonify({"message": "Access denied."}), 403

        file = request.files['file']
        material = request.form.get('material') 
        if not file:
            return jsonify({"message": "No file provided"}), 400

        original_content = file.read()

        # STEP: Generate CP-ABE access policy. "For now we are using this attributes instead of taking from Token"
        access_policy = "((AM and Zone1) and (level5 and DefaultPrinter))"

        # STEP: Call CP-ABE encryption service
        cpabe_encrypt_url = "http://localhost:5001/encrypt"
        encrypt_response = requests.post(cpabe_encrypt_url, json={
            "message": original_content.decode('latin1'),
            "access_policy": access_policy,
        })

        if encrypt_response.status_code != 200:
            return jsonify({"message": "CP-ABE encryption failed"}), 500

        cpabe_data_id = encrypt_response.json()["data_id"]

        headers = {
            'pinata_api_key': PINATA_API_KEY,
            'pinata_secret_api_key': PINATA_API_SECRET
        }
        
        encrypted_payload = encrypt_response.json()
        encrypted_file_content = json.dumps(encrypted_payload).encode('utf-8')

        files = {
            'file': ('encrypted_file.gcode', encrypted_file_content)
        }

        response = requests.post(f"{PINATA_BASE_URL}/pinning/pinFileToIPFS", files=files, headers=headers)
        if response.status_code == 200:
            pinata_response = response.json()
            file_hash = pinata_response['IpfsHash']

            metadata = {
                    "filename": file.filename,
                    "user": data["username"],
                    "file_hash": file_hash,
                    "role": data["role"],
                    "clearance_level": data["clearance_level"],
                    "upload_date": datetime.datetime.utcnow(),
                    "cpabe_data_id": cpabe_data_id,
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

            return jsonify({"message": "File uploaded and encrypted", "file_hash": file_hash, "data_id": cpabe_data_id}), 200
        else:
            return jsonify({"message": "Failed to upload file to Pinata", "error": response.text}), 500

    except jwt.ExpiredSignatureError:
        return jsonify({"message": "Token expired"}), 401
    except jwt.InvalidTokenError:
        return jsonify({"message": "Invalid token"}), 403

@app.route('/store-metadata-bc', methods = ['POST'])
@jwt_required() 
def store_metadata(transaction_id, file_hash, owner):
    url = f"http://localhost:3000/store_metadata"
    payload = {
        "transactionID": transaction_id,
        "fileHash": file_hash,
        "owner": owner
    }
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        print("Metadata stored successfully:", response.json())
    except requests.exceptions.HTTPError as err:
        print("Error storing metadata:", err.response.text)
    except Exception as e:
        print("Error:", str(e))


@app.route('/send-gcode', methods=['POST'])
@jwt_required(required_roles=['admin'], min_clearance=2)
def send_gcode():
    token = request.headers.get("Authorization", "")[7:]
    try:
        data = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
        if data["role"] != "admin" or int(data["clearance_level"]) < 2:
            return jsonify({"message": "Access denied"}), 403
        print("User data logged in :", data)

        file_name = request.json.get("file_name")
        gcode_metadata = gcode_files.find_one({"filename": file_name})
        if not gcode_metadata:
            return jsonify({"message": "File not found"}), 404

        file_hash = gcode_metadata['file_hash']
        ipfs_file = requests.get(f"https://gateway.pinata.cloud/ipfs/{file_hash}").content
        print(f"Fetched file from IPFS with hash: {file_hash}")

        # STEP: Store metadata on Blockchain
        tx_id = f"tx-{int(datetime.datetime.utcnow().timestamp())}"
        store_metadata(tx_id, file_hash, data['username'])
        print(f"Stored metadata on Blockchain with transaction ID: {tx_id}")
        
        # send to AM subsystem
        payload = {
            "file": ipfs_file,
            "data_id": str(gcode_metadata['cpabe_data_id']),
            "sender": data['username']
        }

        response = adapter.send(payload)
        print(f"Adapter send response: {response}")
        return response
    
    except Exception as e:
        return jsonify({"message": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)


