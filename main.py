from flask import Flask, request, render_template, jsonify, url_for
import requests
import os

app = Flask(__name__)

# Define upload and static folders
UPLOAD_FOLDER = "User_uploads"
STATIC_FOLDER = "static"
IMAGE_FOLDER = os.path.join(STATIC_FOLDER, "images")

# Ensure directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(IMAGE_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["IMAGE_FOLDER"] = IMAGE_FOLDER

TARGET_APP_URL = "http://localhost:5002"  # Change this if necessary

ALLOWED_EXTENSIONS = {".gcode", ".nc"}

def allowed_file(filename):
    """Check if the file has an allowed extension."""
    return os.path.splitext(filename)[1].lower() in ALLOWED_EXTENSIONS

def generate_image(gcode_filename):
    """Generate a placeholder toolpath image and save it."""
    image_path = os.path.join(IMAGE_FOLDER, f"{gcode_filename}_toolpath.png")
    
    # Placeholder: Ensure the file exists (replace with actual image generation logic)
    with open(image_path, "w") as f:
        f.write("Generated image data for toolpath.")  # This should be replaced with actual image generation

    return f"images/{gcode_filename}_toolpath.png"  # Return relative path


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        gcode_file = request.files.get("gcode_file")
        material = request.form.get("material")

        if gcode_file and allowed_file(gcode_file.filename):
            gcode_filename = os.path.splitext(gcode_file.filename)[0]
            gcode_extension = os.path.splitext(gcode_file.filename)[1]  

            # Save the G-code file
            gcode_save_path = os.path.join(app.config["UPLOAD_FOLDER"], gcode_filename + gcode_extension)
            gcode_file.save(gcode_save_path)

            # Save material selection in a .txt file
            material_save_path = os.path.join(app.config["UPLOAD_FOLDER"], gcode_filename + ".txt")
            with open(material_save_path, "w") as material_file:
                material_file.write(f"Selected Material: {material}\n")

            # Send files to another app
            try:
                with open(gcode_save_path, "rb") as gcode, open(material_save_path, "rb") as material_txt:
                    files = {"gcode_file": gcode, "txt_file": material_txt}
                    response = requests.post(TARGET_APP_URL, files=files)
                    response_data = response.json()

                # The final toolpath image is always named "final_toolpath.png"
                image_url = url_for('static', filename='images/final_toolpath.png')

                # Redirect to display results
                return render_template("printer_home.html", 
                                       message="Printing is done!", 
                                       material=material, 
                                       gcode_filename=gcode_filename, 
                                       response_data=response_data, 
                                       image_url=image_url)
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
