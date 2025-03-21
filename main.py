from flask import Flask, render_template, request, redirect, url_for
import os

app = Flask(__name__)

# Define the upload folder
UPLOAD_FOLDER = './uploaded_files'
ALLOWED_EXTENSIONS = {'stl', 'gcode', 'nc'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure the upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Check if the file extension is valid
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        # Check if any files were uploaded
        if 'file' not in request.files:
            return 'No file part'
        
        file = request.files['file']
        
        # If there is no file selected, return an error
        if file.filename == '':
            return 'No selected file'
        
        # If the file is valid, save it with a mapped name
        if file and allowed_file(file.filename):
            filename = file.filename
            name_part, extension = os.path.splitext(filename)
            extension = extension.lower()
            
            # Find existing matching file and rename accordingly
            for ext in ['.stl', '.gcode', '.nc']:
                existing_file = os.path.join(app.config['UPLOAD_FOLDER'], name_part + ext)
                if os.path.exists(existing_file):
                    filename = name_part + extension
                    break
            
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            return f'File {filename} uploaded successfully'
        else:
            return 'Invalid file type. Only .stl, .gcode, and .nc files are allowed.'
    
    return render_template('index.html')

if __name__ == '__main__':
    app.run(debug=True)
