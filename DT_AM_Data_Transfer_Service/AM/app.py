
from flask import Flask, request, jsonify
import os
import requests
from werkzeug.utils import secure_filename
import requests
from comms_adapter import load_adapter

app = Flask(__name__)
ENCRYPTED_DIR = "received_files/encrypted"
DECRYPTED_DIR = "received_files/decrypted"
os.makedirs(ENCRYPTED_DIR, exist_ok=True)
os.makedirs(DECRYPTED_DIR, exist_ok=True)

RECEIVER_USERNAME = "AM_User"

CRYPTO_SERVICE_URL = "http://localhost:5001/decrypt"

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

    filename = secure_filename(f"{data_id}.gcode.enc")
    encrypted_path = os.path.join(ENCRYPTED_DIR, filename)
    file.save(encrypted_path)

    response = requests.post(CRYPTO_SERVICE_URL, json={
        "username": RECEIVER_USERNAME,
        "data_id": data_id,
         "role": 'AM',
         "printerName": 'DefaultPrinter',
         "Zone": 'Zone1',
         "accesslevel": '5'
    })

    if response.status_code != 200:
        return jsonify({"error": "Decryption failed", "details": response.json()}), 403

    plaintext = response.json()["plaintext"]
    decrypted_filename = filename.replace('.gcode.enc', '.gcode')
    decrypted_path = os.path.join(DECRYPTED_DIR, decrypted_filename)

    with open(decrypted_path, 'w') as f:
        f.write(plaintext)

    return jsonify({
        "message": "File received and decrypted",
        "decrypted_file": decrypted_filename,
        "sender": sender
    }), 200

if __name__ == "__main__":
    app.run(port=5002, debug=True)

