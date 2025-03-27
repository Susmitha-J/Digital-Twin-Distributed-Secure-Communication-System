from flask import Flask, request, jsonify
import requests
import os

app = Flask(__name__)
UPLOAD_FOLDER = "DT_uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

AM_URL = "http://localhost:5001"  # URL of AM App

@app.route("/dt_files", methods=["POST"])
def receive_from_app():
    """Receives files & confirmation from an external app and forwards them to AM."""
    
    # Ensure request has the required files & data
    if "gcode_file" not in request.files or "txt_file" not in request.files not in request.form:
        return jsonify({"message": "Missing required files or confirmation"}), 400

    gcode_file = request.files["gcode_file"]
    txt_file = request.files["txt_file"]
    #confirmation = request.form["confirmation"]

    #if confirmation not in ["yes", "no"]:
        #return jsonify({"message": "Invalid confirmation selection"}), 400

    # Save received files
    gcode_path = os.path.join(UPLOAD_FOLDER, gcode_file.filename)
    txt_path = os.path.join(UPLOAD_FOLDER, txt_file.filename)

    gcode_file.save(gcode_path)
    txt_file.save(txt_path)

    # Forward files & confirmation to AM
    files = {
        "gcode_file": open(gcode_path, "rb"),
        "txt_file": open(txt_path, "rb")
    }
    data = {"confirmation": "yes"}

    try:
        response = requests.post(AM_URL, files=files, data=data)
        response_data = response.json()
    except requests.exceptions.RequestException as e:
        return jsonify({"message": f"Failed to connect to AM: {str(e)}"}), 500
    print(response.json()) 
    return jsonify(response_data), 200

if __name__ == "__main__":
    app.run(port=5002, debug=True)  # DT listens on all IPs
