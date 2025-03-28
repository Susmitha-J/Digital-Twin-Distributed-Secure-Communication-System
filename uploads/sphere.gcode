; 3D Printed Sphere G-code
; Diameter: 20mm
; Layer height: 0.2mm
; Printer: Generic FDM
G21 ; Set units to millimeters
G90 ; Absolute positioning
M107 ; Turn off fan
M104 S200 ; Set extruder temperature to 200°C
M140 S60 ; Set bed temperature to 60°C
M190 S60 ; Wait for bed to reach temp
M109 S200 ; Wait for extruder to reach temp
G28 ; Home all axes
G92 E0 ; Reset extrusion distance

; Print base layer
G1 Z0.2 F3000
G1 X0 Y10 F1500 ; Move to start
G1 X10 Y0 E0.2 ; Extrude circle
G1 X0 Y-10 E0.4
G1 X-10 Y0 E0.6
G1 X0 Y10 E0.8

; Layered sphere generation
G92 E0 ; Reset extrusion
M106 S255 ; Fan on

G1 Z0.4 ; Move up 0.2mm
G1 X5 Y8 E1.0
G1 X8 Y5 E1.2
G1 X8 Y-5 E1.4
G1 X5 Y-8 E1.6
G1 X-5 Y-8 E1.8
G1 X-8 Y-5 E2.0
G1 X-8 Y5 E2.2
G1 X-5 Y8 E2.4
G1 X5 Y8 E2.6

G1 Z0.6 ; Move up
G1 X4 Y9 E2.8
G1 X9 Y4 E3.0
G1 X9 Y-4 E3.2
G1 X4 Y-9 E3.4
G1 X-4 Y-9 E3.6
G1 X-9 Y-4 E3.8
G1 X-9 Y4 E4.0
G1 X-4 Y9 E4.2
G1 X4 Y9 E4.4

; Keep looping with small radius changes to form a sphere

G1 Z19.8 ; Final top layer
G1 X0 Y0 E5.0 ; Final extrusion

M104 S0 ; Turn off hotend
M140 S0 ; Turn off bed
M107 ; Fan off
G28 X0 ; Home X axis
M84 ; Disable motors
