import os
import re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from flask import Flask, request, render_template, redirect, url_for, send_from_directory, jsonify

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
STATIC_FOLDER = "static"
IMAGE_FOLDER = os.path.join(STATIC_FOLDER, "images")

# Ensure directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(STATIC_FOLDER, exist_ok=True)
os.makedirs(IMAGE_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["IMAGE_FOLDER"] = IMAGE_FOLDER
ALLOWED_EXTENSIONS = {"nc", "gcode"}

# Global storage for AM data
received_data = {}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def parse_gcode(gcode_path):
    """Extracts X, Y, Z coordinates from G-code file."""
    x_coords, y_coords, z_coords = [], [], []
    x, y, z = 0, 0, 0  

    with open(gcode_path, "r") as file:
        lines = file.readlines()
    
    for line in lines:
        match_x = re.search(r'X([-+]?\d*\.?\d+)', line)
        match_y = re.search(r'Y([-+]?\d*\.?\d+)', line)
        match_z = re.search(r'Z([-+]?\d*\.?\d+)', line)

        if match_x:
            x = float(match_x.group(1))
        if match_y:
            y = float(match_y.group(1))
        if match_z:
            z = float(match_z.group(1))

        if "G1" in line:  
            x_coords.append(x)
            y_coords.append(y)
            z_coords.append(z)

    return np.array(x_coords), np.array(y_coords), np.array(z_coords)

def plot_filled_gcode(x_coords, y_coords, z_coords, output_path):
    """Creates and saves a filled 3D plot of the toolpath."""
    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_subplot(111, projection="3d")

    if len(x_coords) >= 4:
        points = np.column_stack((x_coords, y_coords, z_coords))
        tri = Delaunay(points[:, :2])  
        ax.plot_trisurf(points[:, 0], points[:, 1], points[:, 2], triangles=tri.simplices, cmap="coolwarm", alpha=0.8)

    ax.set_xlabel("X Axis")
    ax.set_ylabel("Y Axis")
    ax.set_zlabel("Z Axis")
    ax.set_title("3D Filled Toolpath Visualization")
    ax.view_init(elev=45, azim=45)

    plt.savefig(output_path, dpi=100)
    plt.close()

@app.route("/", methods=["GET", "POST"])
def upload_file():
    """Handles file uploads and displays the visualization + AM data."""
    global received_data  # Use stored data from AM

    image_url = None
    if request.method == "POST":
        if "file" not in request.files:
            return "No file uploaded!"
        
        file = request.files["file"]
        if file.filename == "":
            return "No selected file!"
        
        if file and allowed_file(file.filename):
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
            file.save(filepath)

            x_coords, y_coords, z_coords = parse_gcode(filepath)
            if x_coords.size == 0:
                return "Error: No valid movement found in G-code!"
            
            # Generate and save the final image
            output_image_path = os.path.join(IMAGE_FOLDER, "final_toolpath.png")
            plot_filled_gcode(x_coords, y_coords, z_coords, output_image_path)

            image_url = url_for("get_image", filename="final_toolpath.png")

    return render_template("printer_home.html", image_url=image_url, received_data=received_data)

@app.route("/process", methods=["POST"])
def process_data():
    """Receives and stores data from AM app."""
    global received_data

    data = request.get_json()
    if not data:
        return jsonify({"message": "No data received"}), 400

    received_data = {
        "message": data.get("message", "No message received"),
        "material": data.get("material", "Unknown"),
        "melting_temperature": data.get("melting_temperature", "Unknown")
    }

    return jsonify({"message": "Data received successfully", "status": "success"}), 200

@app.route("/static/images/<filename>")
def get_image(filename):
    return send_from_directory(app.config["IMAGE_FOLDER"], filename)

if __name__ == "__main__":
    app.run(port=5003, debug=True)
