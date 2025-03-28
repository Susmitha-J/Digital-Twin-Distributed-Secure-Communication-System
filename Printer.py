
import os
import re
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Set a non-interactive backend
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from flask import Flask, request, render_template, redirect, url_for, send_from_directory
import subprocess

app = Flask(__name__)

# Upload folder
UPLOAD_FOLDER = "uploads"
VIDEO_FOLDER = "video"
STATIC_FOLDER = "static"
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

if not os.path.exists(STATIC_FOLDER):
    os.makedirs(STATIC_FOLDER)

if not os.path.exists(VIDEO_FOLDER):
    os.makedirs(VIDEO_FOLDER)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["STATIC_FOLDER"] = STATIC_FOLDER
app.config["VIDEO_FOLDER"] = VIDEO_FOLDER
ALLOWED_EXTENSIONS = {"nc", "gcode"}

# Function to check valid files
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# Function to extract coordinates from G-code
def parse_gcode(gcode_path):
    x_coords, y_coords, z_coords = [], [], []
    x, y, z = 0, 0, 0  # Default positions

    with open(gcode_path, "r") as file:
        for line in file:
            # Extract X, Y, Z values from G1 commands
            match_x = re.search(r'X([-+]?\d*\.?\d+)', line)
            match_y = re.search(r'Y([-+]?\d*\.?\d+)', line)
            match_z = re.search(r'Z([-+]?\d*\.?\d+)', line)

            if match_x:
                x = float(match_x.group(1))
            if match_y:
                y = float(match_y.group(1))
            if match_z:
                z = float(match_z.group(1))

            if "G1" in line:  # Only add when movement happens
                x_coords.append(x)
                y_coords.append(y)
                z_coords.append(z)

    return x_coords, y_coords, z_coords

# Function to generate 3D plot (one frame of the video)
def plot_gcode(x_coords, y_coords, z_coords, frame_number, output_path):
    fig = plt.figure()
    ax = fig.add_subplot(111, projection="3d")

    # Plot the coordinates
    ax.plot(x_coords[:frame_number], y_coords[:frame_number], z_coords[:frame_number], color="red", label="Toolpath")
    ax.scatter(x_coords[0], y_coords[0], z_coords[0], color="green", s=50, label="Start")  # Start point
    ax.scatter(x_coords[-1], y_coords[-1], z_coords[-1], color="blue", s=50, label="End")  # End point

    ax.set_xlabel("X Axis")
    ax.set_ylabel("Y Axis")
    ax.set_zlabel("Z Axis")
    ax.set_title("3D Toolpath Visualization")
    ax.legend()

    plt.savefig(output_path)  # Save plot as image
    plt.close()  # Close the plot to release memory

# Function to create a video from frames using FFmpeg
def create_video_from_frames(frame_folder, video_output_path):
    # Use FFmpeg to create a video from the saved frames
    subprocess.run([
        "ffmpeg", 
        "-framerate", "10", 
        "-i", os.path.join(frame_folder, "frame_%04d.png"),  # Input frames
        "-c:v", "libx264", 
        "-pix_fmt", "yuv420p", 
        video_output_path
    ])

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

            # Extract G-code coordinates
            x_coords, y_coords, z_coords = parse_gcode(filepath)

            # Check if valid coordinates exist
            if not x_coords:
                return "Error: No valid movement found in G-code!"

            # Create video frames
            frame_folder = os.path.join(app.config["VIDEO_FOLDER"], "frames")
            if not os.path.exists(frame_folder):
                os.makedirs(frame_folder)

            for i in range(1, len(x_coords) + 1):
                plot_path = os.path.join(frame_folder, f"frame_{i:04d}.png")
                plot_gcode(x_coords, y_coords, z_coords, i, plot_path)

            # Create video from frames
            video_output_path = os.path.join(app.config["VIDEO_FOLDER"], "toolpath_video.mp4")
            create_video_from_frames(frame_folder, video_output_path)

            # Serve the video
            return redirect(url_for("show_video"))

    return render_template("printer_home.html")

@app.route("/video")
def show_video():
    # Serve the video file
    return send_from_directory(app.config["VIDEO_FOLDER"], "toolpath_video.mp4")

if __name__ == "__main__":
    app.run(debug=True)

