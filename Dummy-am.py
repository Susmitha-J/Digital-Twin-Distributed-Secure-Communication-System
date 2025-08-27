
from flask import Flask, request, jsonify
import os
import requests
from werkzeug.utils import secure_filename
import requests

app = Flask(__name__)
ENCRYPTED_DIR = "received_files/encrypted"
DECRYPTED_DIR = "received_files/decrypted"
os.makedirs(ENCRYPTED_DIR, exist_ok=True)
os.makedirs(DECRYPTED_DIR, exist_ok=True)

RECEIVER_USERNAME = "AM_user"
CRYPTO_SERVICE_URL = "http://localhost:5001/decrypt"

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
         "printerName": 'DefaultPrinter',
         "Zone": 'Zone1',
         "accesslevel": '1'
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
    # response = requests.post("http://localhost:5001/generate_key", json={
    #     "username": RECEIVER_USERNAME,
    #     "static_attributes": [
    #         "printerName=DefaultPrinter",
    #         "zone=Zone1",
    #         "accesslevel=5",
    #         "role=AM"
    #     ],
    #     "dynamic_attributes": []
    # })
    # print(response)
    app.run(port=5002, debug=True)

