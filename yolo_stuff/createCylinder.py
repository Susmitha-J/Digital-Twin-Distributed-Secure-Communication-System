import os
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from datetime import datetime

def plot_cylinder(ax, center, radius, height, color):
    z = np.linspace(0, height, 200)
    theta = np.linspace(0, 2 * np.pi, 200)
    theta_grid, z_grid = np.meshgrid(theta, z)
    x_grid = center[0] + radius * np.cos(theta_grid)
    y_grid = center[1] + radius * np.sin(theta_grid)
    z_grid = center[2] + z_grid

    ax.plot_surface(x_grid, y_grid, z_grid, color=color, linewidth=0, antialiased=True, alpha=0.8, shade=True)

def set_axes_equal(ax):
    x_limits = ax.get_xlim3d()
    y_limits = ax.get_ylim3d()
    z_limits = ax.get_zlim3d()

    x_range = abs(x_limits[1] - x_limits[0])
    x_middle = np.mean(x_limits)
    y_range = abs(y_limits[1] - y_limits[0])
    y_middle = np.mean(y_limits)
    z_range = abs(z_limits[1] - z_limits[0])
    z_middle = np.mean(z_limits)

    plot_radius = 0.5 * max([x_range, y_range, z_range])

    ax.set_xlim3d([x_middle - plot_radius, x_middle + plot_radius])
    ax.set_ylim3d([y_middle - plot_radius, y_middle + plot_radius])
    ax.set_zlim3d([z_middle - plot_radius, z_middle + plot_radius])

def generate_cylinder_plot(num_cylinders, save_folder="cylinders_output"):
    os.makedirs(save_folder, exist_ok=True)

    fig = plt.figure(figsize=(12, 10))
    ax = fig.add_subplot(111, projection='3d')

    centers = np.random.uniform(-10, 10, (num_cylinders, 3))
    radii = np.random.uniform(0.5, 2.0, num_cylinders)
    heights = np.random.uniform(1.0, 5.0, num_cylinders)

    for i in range(num_cylinders):
        color = np.random.rand(3,)
        plot_cylinder(ax, centers[i], radii[i], heights[i], color=color)

    ax.set_xlabel('X')
    ax.set_ylabel('Y')
    ax.set_zlabel('Z')
    ax.set_title(f'3D Plot of {num_cylinders} Cylinders')

    set_axes_equal(ax)

    plt.tight_layout()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"cylinder_{timestamp}.png"
    filepath = os.path.join(save_folder, filename)
    plt.savefig(filepath, dpi=300)
    plt.close()

    return filepath

# Example usage
for i in range(25):
    generate_cylinder_plot(num_cylinders=3)
