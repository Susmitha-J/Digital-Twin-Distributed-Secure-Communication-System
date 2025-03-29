import os
import re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Line3DCollection
from flask import Flask, request, render_template, redirect, url_for, send_from_directory
import subprocess
import shutil

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
VIDEO_FOLDER = "video"
FRAME_FOLDER = os.path.join(VIDEO_FOLDER, "frames")
STATIC_FOLDER = "static"

# Ensure directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(STATIC_FOLDER, exist_ok=True)
os.makedirs(VIDEO_FOLDER, exist_ok=True)
os.makedirs(FRAME_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["STATIC_FOLDER"] = STATIC_FOLDER
app.config["VIDEO_FOLDER"] = VIDEO_FOLDER
ALLOWED_EXTENSIONS = {"nc", "gcode"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def parse_gcode(gcode_path):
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

def plot_gcode(x_coords, y_coords, z_coords, frame_number, output_path):
    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_subplot(111, projection="3d")
    
    sampled_indices = np.linspace(0, frame_number - 1, min(frame_number, 500), dtype=int)
    x_sampled, y_sampled, z_sampled = x_coords[sampled_indices], y_coords[sampled_indices], z_coords[sampled_indices]

    points = np.array([x_sampled, y_sampled, z_sampled]).T.reshape(-1, 1, 3)
    segments = np.concatenate([points[:-1], points[1:]], axis=1)
    
    cmap = plt.get_cmap("coolwarm")
    lc = Line3DCollection(segments, cmap=cmap, linewidth=2)
    lc.set_array(np.linspace(0, 1, len(segments)))
    
    ax.add_collection3d(lc)
    ax.set_xlim(min(x_sampled), max(x_sampled))
    ax.set_ylim(min(y_sampled), max(y_sampled))
    ax.set_zlim(min(z_sampled), max(z_sampled))
    ax.set_xlabel("X Axis")
    ax.set_ylabel("Y Axis")
    ax.set_zlabel("Z Axis")
    ax.set_title("3D Toolpath Visualization")
    ax.view_init(elev=30, azim=45)
    
    plt.savefig(output_path, dpi=100)
    plt.close()

def create_video_from_frames():
    video_output_path = os.path.join(VIDEO_FOLDER, "toolpath_video.mp4")

    # Corrected `ffmpeg` command to ensure sequential ordering
    command = [
        "ffmpeg",
        "-y",  # Overwrite existing file
        "-framerate", "10",  # Adjust frame rate for better video
        "-i", os.path.join(FRAME_FOLDER, "frame_%04d.png"),  # Ensure sequential ordering
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        video_output_path
    ]

    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    print("FFmpeg Output:", result.stdout)
    print("FFmpeg Error:", result.stderr)

@app.route("/", methods=["GET", "POST"])
def upload_file():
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
            
            # Clear old frames before generating new ones
            shutil.rmtree(FRAME_FOLDER, ignore_errors=True)
            os.makedirs(FRAME_FOLDER, exist_ok=True)

            frame_interval = max(1, len(x_coords) // 100)  # Reduce number of frames for speed
            for i, frame_num in enumerate(range(1, len(x_coords), frame_interval), start=1):
                plot_path = os.path.join(FRAME_FOLDER, f"frame_{i:04d}.png")  # Sequential naming
                plot_gcode(x_coords, y_coords, z_coords, frame_num, plot_path)

            # Generate the video
            create_video_from_frames()

            return redirect(url_for("show_video"))
    
    return render_template("printer_home.html")

@app.route("/video")
def show_video():
    return send_from_directory(app.config["VIDEO_FOLDER"], "toolpath_video.mp4")

if __name__ == "__main__":
    app.run(debug=True)
