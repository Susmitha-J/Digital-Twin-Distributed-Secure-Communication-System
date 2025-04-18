import os
import random
import shutil

def split_dataset(source_folder, train_folder='train', val_folder='val', train_ratio=0.8, seed=None):
    if not os.path.exists(source_folder):
        raise ValueError(f"Source folder '{source_folder}' does not exist.")

    # Set random seed for reproducibility
    if seed is not None:
        random.seed(seed)

    # Get list of files
    files = [f for f in os.listdir(source_folder) if os.path.isfile(os.path.join(source_folder, f))]
    random.shuffle(files)

    # Split
    split_index = int(len(files) * train_ratio)
    train_files = files[:split_index]
    val_files = files[split_index:]

    # Prepare destination folders
    os.makedirs(train_folder, exist_ok=True)
    os.makedirs(val_folder, exist_ok=True)

    # Move files
    for f in train_files:
        shutil.copy2(os.path.join(source_folder, f), os.path.join(train_folder, f))
    for f in val_files:
        shutil.copy2(os.path.join(source_folder, f), os.path.join(val_folder, f))

    print(f"✅ Moved {len(train_files)} files to '{train_folder}/'")
    print(f"✅ Moved {len(val_files)} files to '{val_folder}/'")

# Example usage:
split_dataset('dataset')
