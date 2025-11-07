; Start of G-code for cylinder
G21 ; Set units to millimeters
G90 ; Use absolute positioning

; Set temperatures
M104 S200 ; Set extruder temperature to 200°C
M140 S60  ; Set bed temperature to 60°C
M190 S60  ; Wait for bed temperature to reach 60°C
M109 S200 ; Wait for extruder to reach 200°C

; Start printing the cylinder
G1 Z0.2 F1200 ; Move to the starting height
G1 X10 Y0 E0.5 F1500 ; Move to the center and start extruding

; Layer 1: Print first layer (circle outline)
G1 X10 Y0 E1 F1500 ; Move 10mm in the X direction, extruding
G2 X10 Y0 I-10 J0 E2 ; Draw a circle with radius 10mm (clockwise)

; Layer 2: Move up to next layer
G1 Z2.2 F1200 ; Move to Z=2.2 mm for the second layer
G2 X10 Y0 I-10 J0 E3 ; Print the same circle at the new layer height

; Layer 3
G1 Z4.2 F1200 ; Move to Z=4.2 mm for the third layer
G2 X10 Y0 I-10 J0 E4 ; Print the same circle at the new layer height

; Layer 4
G1 Z6.2 F1200 ; Move to Z=6.2 mm for the fourth layer
G2 X10 Y0 I-10 J0 E5 ; Print the same circle at the new layer height

; Layer 5
G1 Z8.2 F1200 ; Move to Z=8.2 mm for the fifth layer
G2 X10 Y0 I-10 J0 E6 ; Print the same circle at the new layer height

; Layer 6
G1 Z10.2 F1200 ; Move to Z=10.2 mm for the sixth layer
G2 X10 Y0 I-10 J0 E7 ; Print the same circle at the new layer height

; Layer 7
G1 Z12.2 F1200 ; Move to Z=12.2 mm for the seventh layer
G2 X10 Y0 I-10 J0 E8 ; Print the same circle at the new layer height

; Layer 8
G1 Z14.2 F1200 ; Move to Z=14.2 mm for the eighth layer
G2 X10 Y0 I-10 J0 E9 ; Print the same circle at the new layer height

; Layer 9
G1 Z16.2 F1200 ; Move to Z=16.2 mm for the ninth layer
G2 X10 Y0 I-10 J0 E10 ; Print the same circle at the new layer height

; Layer 10
G1 Z18.2 F1200 ; Move to Z=18.2 mm for the tenth layer
G2 X10 Y0 I-10 J0 E11 ; Print the same circle at the new layer height

; End of print
M104 S0 ; Turn off extruder
M140 S0 ; Turn off bed
M84 ; Disable motors