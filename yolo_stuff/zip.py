import os
import zipfile

def zip_folder(folder_path, output_path=None):
    """
    Zips the contents of a folder.

    Args:
        folder_path (str): Path to the folder to zip.
        output_path (str, optional): Path for the output zip file.
                                     If None, uses folder name with .zip extension.
    Returns:
        str: Path to the created zip file.
    """
    if not os.path.isdir(folder_path):
        raise ValueError(f"'{folder_path}' is not a valid directory.")

    if output_path is None:
        output_path = folder_path.rstrip("/\\") + ".zip"

    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, folder_path)
                zipf.write(file_path, arcname)

    return output_path

zip_path = zip_folder("labels")
print(f"Zipped folder saved at: {zip_path}")
