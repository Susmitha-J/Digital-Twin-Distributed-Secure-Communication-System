from flask import Flask, request, render_template, jsonify
import requests
import os

app = Flask(__name__)
UPLOAD_FOLDER = "User_uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

TARGET_APP_URL = "http://localhost:5002"  # Change this to the correct endpoint

ALLOWED_EXTENSIONS = {".gcode", ".nc"}

def allowed_file(filename):
    """Check if file has an allowed extension."""
    return os.path.splitext(filename)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        gcode_file = request.files.get("gcode_file")
        material = request.form.get("material")  # Get selected material

        if gcode_file and allowed_file(gcode_file.filename):
            # Extract the base name (without extension) from the G-code file
            gcode_filename = os.path.splitext(gcode_file.filename)[0]
            gcode_extension = os.path.splitext(gcode_file.filename)[1]  # Keep original extension
            
            # Save the G-code file
            gcode_save_path = os.path.join(app.config["UPLOAD_FOLDER"], gcode_filename + gcode_extension)
            gcode_file.save(gcode_save_path)

            # Save the material selection in a .txt file with the same name as the G-code file
            material_save_path = os.path.join(app.config["UPLOAD_FOLDER"], gcode_filename + ".txt")
            with open(material_save_path, "w") as material_file:
                material_file.write(f"Selected Material: {material}\n")

            # Send files to another app running on localhost
            try:
                with open(gcode_save_path, "rb") as gcode, open(material_save_path, "rb") as material_txt:
                    files = {
                        "gcode_file": gcode,
                        "txt_file": material_txt
                    }
                    response = requests.post(TARGET_APP_URL, files=files)
                    response_data = response.json()

                return f'''
                    <script>
                        alert("Files successfully uploaded and sent! Response: {response_data.get('message', 'Success')}");
                        window.location.href = "/";
                    </script>
                '''
            except requests.exceptions.RequestException as e:
                return f'''
                    <script>
                        alert("Failed to send files to the target app: {str(e)}");
                        window.location.href = "/";
                    </script>
                '''
        else:
            return '''
                <script>
                    alert("Invalid file type! Only G-code (.gcode, .nc) files are allowed.");
                    window.location.href = "/";
                </script>
            '''

    return render_template("index.html")

if __name__ == "__main__":
    app.run(debug=True)
