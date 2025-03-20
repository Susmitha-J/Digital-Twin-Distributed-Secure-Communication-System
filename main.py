from flask import Flask, render_template, request, redirect, url_for
import os

app = Flask(__name__)

# Define the upload folder and allowed file types
UPLOAD_FOLDER = './uploaded_stl_files'
ALLOWED_EXTENSIONS = {'stl'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Check if the file extension is valid
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        # Check if a file is part of the request
        if 'file' not in request.files:
            return 'No file part'
        file = request.files['file']
        
        # If there is no file selected, return an error
        if file.filename == '':
            return 'No selected file'
        
        # If the file is valid, save it
        if file and allowed_file(file.filename):
            filename = file.filename
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            return f'File {filename} uploaded successfully'
    
    return render_template('index.html')

if __name__ == '__main__':
    app.run(debug=True)
