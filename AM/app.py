from flask import Flask, request, jsonify
import requests

app = Flask(__name__)

# CP-ABE service endpoint
CPABE_DECRYPT_URL = "http://localhost:5001/decrypt"

@app.route('/receive', methods=['POST'])
def receive_encrypted_data():
    data = request.get_json()
    data_id = data.get("data_id")
    sender = data.get("from")

    if not data_id:
        return jsonify({"message": "Missing data_id"}), 400

    # Use your receiver's username — it must match one registered in CP-ABE
    receiver_username = "printer01"

    # Step: Call CP-ABE /decrypt
    decrypt_response = requests.post(CPABE_DECRYPT_URL, json={
        "username": receiver_username,
        "data_id": data_id
    })

    if decrypt_response.status_code != 200:
        return jsonify({
            "message": "Decryption failed",
            "error": decrypt_response.json()
        }), 403

    response_data = decrypt_response.json()

    return jsonify({
        "message": "Decryption successful",
        "sender": sender,
        "gcode_content": response_data.get("plaintext")
    }), 200

if __name__ == "__main__":
    app.run(port=6000, debug=True)
