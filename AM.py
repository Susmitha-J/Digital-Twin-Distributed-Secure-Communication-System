from flask import Flask, request, jsonify
import os
import re
import requests  # To send data to another API

app = Flask(__name__)
UPLOAD_FOLDER = "AM_uploads"
TARGET_API_URL = "http://localhost:5003/process"  # Change this if needed

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def extract_temperature(gcode_path):
    """Extracts the first occurrence of a melting temperature from a .gcode file"""
    temp_pattern = re.compile(r"M104 S(\d+)")  # Searches for commands like M104 S200
    with open(gcode_path, "r") as file:
        for line in file:
            match = temp_pattern.search(line)
            if match:
                return match.group(1)  # Return the first temperature found
    return "Unknown"  # Return unknown if no temperature is found

@app.route('/', methods=['POST'])
def receive_data():
    """Handles receiving files and confirmation from DT"""
    if 'gcode_file' not in request.files or 'txt_file' not in request.files:
        return jsonify({"message": "Missing required files"}), 400

    confirmation = request.form.get("confirmation")
    if confirmation not in ["yes", "no"]:
        return jsonify({"message": "Invalid confirmation message"}), 400

    # Save uploaded files
    gcode_file = request.files['gcode_file']
    txt_file = request.files['txt_file']

    gcode_filename = os.path.join(UPLOAD_FOLDER, gcode_file.filename)
    txt_filename = os.path.join(UPLOAD_FOLDER, txt_file.filename)

    gcode_file.save(gcode_filename)
    txt_file.save(txt_filename)

    if confirmation == "no":
        return jsonify({"message": "The design is not valid. Process halted."}), 200

    # Extract material from the .txt file
    with open(txt_filename, "r") as txt:
        material = txt.readline().strip().replace("Selected Material: ", "")

    # Extract melting temperature from the .gcode file
    temperature = extract_temperature(gcode_filename)

    # Prepare data payload
    payload = {
        "message": "Feedstock preparation is done, ready to print.",
        "material": material,
        "melting_temperature": temperature
    }

    files = {
        "gcode_file": open(gcode_filename, "rb")  # Send the actual G-code file
    }

    try:
        # Send JSON + G-code file to processing API
        response = requests.post(TARGET_API_URL, data=payload, files=files)
        response_data = response.json()
        return jsonify(response_data), response.status_code  # Return response from the second API
    except requests.exceptions.RequestException as e:
        return jsonify({"message": "Failed to connect to the processing API", "error": str(e)}), 500
    finally:
        files["gcode_file"].close()  # Ensure the file is closed after sending

if __name__ == '__main__':
    app.run(port=5001, debug=True)  # AM app runs on port 5001
