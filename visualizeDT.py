import os
import plotly.graph_objects as go

def generate_toolpath_plot(gcode_filename, output_dir="plots"):
    """
    Generates a 3D plot of the toolpath from a G-code file and saves it as a PNG image.

    Args:
        gcode_filename (str): Path to the G-code file.
        output_dir (str): Directory to save the plot. Defaults to "plots".
    """
    def parse_gcode(filename):
        x_coords, y_coords, z_coords = [], [], []

        with open(filename, 'r') as f:
            for line in f:
                if line.startswith("G1") or line.startswith("G0"):
                    words = line.split()
                    x = y = z = None
                    for word in words:
                        if word.startswith('X'):
                            x = float(word[1:])
                        elif word.startswith('Y'):
                            y = float(word[1:])
                        elif word.startswith('Z'):
                            z = float(word[1:])
                    if x is not None and y is not None:
                        x_coords.append(x)
                        y_coords.append(y)
                        z_coords.append(z if z is not None else (z_coords[-1] if z_coords else 0))
        return x_coords, y_coords, z_coords

    # ✅ Parse the G-code
    x_vals, y_vals, z_vals = parse_gcode(gcode_filename)
    if not x_vals:
        print("⚠️ No valid toolpath found in the G-code.")
        return

    # 🎨 Normalize Z values for coloring
    z_min, z_max = min(z_vals), max(z_vals)
    color_vals = [(z - z_min) / (z_max - z_min) for z in z_vals]

    # 📈 Create the 3D plot
    fig = go.Figure()
    fig.add_trace(go.Scatter3d(
        x=x_vals, y=y_vals, z=z_vals,
        mode='lines',
        line=dict(
            width=2,
            color=color_vals,
            colorscale="Cividis"
        ),
        opacity=0.6,
        name="Toolpath"
    ))

    fig.update_layout(
        title="3D G-code Toolpath",
        scene=dict(
            xaxis_title="X Axis",
            yaxis_title="Y Axis",
            zaxis_title="Z Axis",
            aspectmode='auto',
            bgcolor="rgba(255,255,255,0)"
        ),
        margin=dict(l=0, r=0, b=0, t=40)
    )

    # 💾 Save the plot
    os.makedirs(output_dir, exist_ok=True)
    filename = os.path.splitext(os.path.basename(gcode_filename))[0]
    png_path = os.path.join(output_dir, f"{filename}_toolpath.png")
    fig.write_image(png_path)  # This uses kaleido under the hood
    print(f"✅ PNG plot saved to: {png_path}")

# Example usage:
generate_toolpath_plot("g_codes_organized/cylinder2.gcode")
