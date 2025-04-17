import os

def count_items_in_folder(folder_path):
    if not os.path.exists(folder_path):
        print(f"Folder '{folder_path}' does not exist.")
        return 0

    # List all items (files and directories)
    items = os.listdir(folder_path)
    return len(items)

# Example usage
folder = "cylinders_output"
print(f"Number of items in '{folder}':", count_items_in_folder(folder))
