# How Dummy AM Works
### main.py 
It is the user interface where the user uploads the gcode file and chooses the specific material for the printer
### DT.py
It is the shell of the Digital Twin. It gets the .gcode and .txt files from the user and scans them and sends them back with a confirmation message to AM.py
### AM.py
AM.py recieves the files from DT.py and moves on to the Printer.py to process the final output shape from the .gcode file

## Construction:
1. clone the repo
2. Utilize the requirements.txt
3. Run DT.py and AM.py and then run main.py to experiment and play 
 

