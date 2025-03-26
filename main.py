from flask import Flask, render_template, request, redirect
import os

app = Flask(__name__)
UPLOAD_FOLDER = "./uploaded_files"
ALLOWED_EXTENSIONS = {'stl', 'gcode'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        stl_file = request.files.get("stl_file")
        gcode_file = request.files.get("gcode_file")
        material = request.form.get("material")  # Get selected material

        if stl_file and allowed_file(stl_file.filename) and gcode_file and allowed_file(gcode_file.filename):
            # Extract the name (without extension) from the STL file
            stl_filename = os.path.splitext(stl_file.filename)[0]
            
            # Save the STL file with its original name
            stl_save_path = os.path.join(app.config['UPLOAD_FOLDER'], stl_filename + ".stl")
            stl_file.save(stl_save_path)

            # Rename and save the G-code file with the same name as the STL file
            gcode_extension = os.path.splitext(gcode_file.filename)[1]  # Keep original extension (.gcode or .nc)
            gcode_save_path = os.path.join(app.config['UPLOAD_FOLDER'], stl_filename + gcode_extension)
            gcode_file.save(gcode_save_path)

            # Save the material selection in a .txt file with the same name as the STL file
            material_save_path = os.path.join(app.config['UPLOAD_FOLDER'], stl_filename + ".txt")
            with open(material_save_path, "w") as material_file:
                material_file.write(f"Selected Material: {material}\n")

            return '''
                <script>
                    alert("Files successfully uploaded!");
                    window.location.href = "/";
                </script>
            '''
        else:
            return '''
                <script>
                    alert("Invalid file type! Only STL, G-code (.gcode, .nc) files are allowed.");
                    window.location.href = "/";
                </script>
            '''

    return render_template('index.html')

if __name__ == '__main__':
    app.run(debug=True)
