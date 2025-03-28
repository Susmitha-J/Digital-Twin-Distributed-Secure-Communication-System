; Hollow Cylinder G-code
; Radius: 10mm | Height: 20mm | Layer Height: 0.2mm
G21 ; Set units to mm
G90 ; Absolute positioning
M107 ; Turn off fan
M104 S200 ; Set extruder temp to 200°C
M140 S60 ; Set bed temp to 60°C
M190 S60 ; Wait for bed temp
M109 S200 ; Wait for extruder temp
G28 ; Home all axes
G92 E0 ; Reset extrusion

; Print base ring (bottom circle)
G1 Z0.2 F3000
G1 X10 Y0 F1500
G2 X-10 Y0 I-10 J0 E1.5
G2 X10 Y0 I10 J0 E3.0

; Generate hollow cylinder skeleton
M106 S255 ; Fan on

G92 E0 ; Reset extrusion
G1 Z0.4 ; Move up
G1 X10 Y0 E0.1
G2 X-10 Y0 I-10 J0 E1.5
G2 X10 Y0 I10 J0 E3.0

; Repeat for each layer
G1 Z0.6
G1 X10 Y0 E0.1
G2 X-10 Y0 I-10 J0 E1.5
G2 X10 Y0 I10 J0 E3.0

G1 Z0.8
G1 X10 Y0 E0.1
G2 X-10 Y0 I-10 J0 E1.5
G2 X10 Y0 I10 J0 E3.0

; Keep looping until 20mm height
G1 Z20
G1 X10 Y0 E0.1
G2 X-10 Y0 I-10 J0 E1.5
G2 X10 Y0 I10 J0 E3.0

; Finish print
M104 S0 ; Turn off hotend
M140 S0 ; Turn off bed
M107 ; Fan off
G28 X0 ; Home X
M84 ; Disable motors
