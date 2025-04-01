from flask import Flask, request, render_template, jsonify, redirect, url_for
import requests
import os

app = Flask(__name__)
UPLOAD_FOLDER = "User_uploads"
STATIC_FOLDER = "static"
IMAGE_FOLDER = os.path.join(STATIC_FOLDER, "images")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(IMAGE_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["IMAGE_FOLDER"] = IMAGE_FOLDER

TARGET_APP_URL = "http://localhost:5002"  # Change this to the correct endpoint

ALLOWED_EXTENSIONS = {".gcode", ".nc"}

def allowed_file(filename):
    """Check if file has an allowed extension."""
    return os.path.splitext(filename)[1].lower() in ALLOWED_EXTENSIONS

def generate_image(gcode_filename):
    """Generate a 3D image of the toolpath based on the G-code."""
    # Here you would add the code to generate and save the image based on the G-code file
    # For example, let's assume the image is saved with the same base name as the G-code file.
    image_path = os.path.join(IMAGE_FOLDER, gcode_filename + "_toolpath.png")
    # Add your toolpath generation and saving code here
    # This is just a placeholder for now:
    with open(image_path, 'w') as f:
        f.write("Generated image data for toolpath.")  # Simulating an image file for now
    return image_path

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

                # Generate and save the toolpath image
                image_path = generate_image(gcode_filename)

                # Pass data to the printer_home.html template, including the image path
                return render_template("printer_home.html", message="Files successfully uploaded and sent!", 
                                       material=material, gcode_filename=gcode_filename, 
                                       response_data=response_data, image_url=image_path)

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
