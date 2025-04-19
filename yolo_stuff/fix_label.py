import os

def remap_class_ids(folder_path):
    # Mapping old class IDs to new ones
    class_map = {"15": "0", "16": "1", "17": "2", "18": "3"}
    
    for filename in os.listdir(folder_path):
        if filename.endswith(".txt"):
            file_path = os.path.join(folder_path, filename)

            with open(file_path, "r") as f:
                lines = f.readlines()

            new_lines = []
            for line in lines:
                parts = line.strip().split()
                if parts:
                    class_id = parts[0]
                    if class_id in class_map:
                        parts[0] = class_map[class_id]
                    new_lines.append(" ".join(parts) + "\n")

            with open(file_path, "w") as f:
                f.writelines(new_lines)

    print(f"✅ All label files in '{folder_path}' have been updated.")

remap_class_ids("labels/test")
