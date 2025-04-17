import os
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from datetime import datetime

def plot_hemisphere(ax, center, radius, color, upper=True):
    u = np.linspace(0, 2 * np.pi, 200)
    v = np.linspace(0, np.pi / 2, 200) if upper else np.linspace(np.pi / 2, np.pi, 200)

    x = center[0] + radius * np.outer(np.cos(u), np.sin(v))
    y = center[1] + radius * np.outer(np.sin(u), np.sin(v))
    z = center[2] + radius * np.outer(np.ones_like(u), np.cos(v))
    ax.plot_surface(x, y, z, color=color, linewidth=0, antialiased=True, alpha=0.8, shade=True)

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

def generate_hemisphere_plot(num_hemispheres, save_folder="hemispheres_output"):
    os.makedirs(save_folder, exist_ok=True)

    fig = plt.figure(figsize=(12, 10))
    ax = fig.add_subplot(111, projection='3d')

    centers = np.random.uniform(-10, 10, (num_hemispheres, 3))
    radii = np.random.uniform(0.5, 2.0, num_hemispheres)

    for i in range(num_hemispheres):
        color = np.random.rand(3,)
        upper = np.random.choice([True, False])  # randomly choose upper or lower hemisphere
        plot_hemisphere(ax, centers[i], radii[i], color=color, upper=upper)

    ax.set_xlabel('X')
    ax.set_ylabel('Y')
    ax.set_zlabel('Z')
    ax.set_title(f'3D Plot of {num_hemispheres} Hemispheres')

    set_axes_equal(ax)

    plt.tight_layout()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"hemisphere_{timestamp}.png"
    filepath = os.path.join(save_folder, filename)
    plt.savefig(filepath, dpi=300)
    plt.close()

    return filepath

# Example usage
for i in range(40):
    generate_hemisphere_plot(num_hemispheres=2)
