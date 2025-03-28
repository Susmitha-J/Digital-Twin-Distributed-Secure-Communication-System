; Cube G-code
; Initialize printer settings
G21          ; Set units to millimeters
G90          ; Use absolute positioning
M107         ; Fan off
M104 S200    ; Set extruder temperature to 200C (adjust as needed)
M140 S60     ; Set heated bed temperature to 60C (adjust as needed)
M190 S60     ; Wait for heated bed to reach 60C
M109 S200    ; Wait for extruder to reach 200C

; Start of the print
G28          ; Home all axes

; Layer 1: Base layer
G1 Z0.2 F1200 ; Move to the starting height of 0.2mm (adjust based on your printer)
G1 X0 Y0 F1500 ; Move to starting point (0,0)
G1 E0.5 F200 ; Start extruding

; Print the first layer of the cube (20mm x 20mm square)
G1 X20 Y0 E1 ; Move to X=20 Y=0 and extrude
G1 X20 Y20 E2 ; Move to X=20 Y=20 and extrude
G1 X0 Y20 E3  ; Move to X=0 Y=20 and extrude
G1 X0 Y0 E4   ; Move back to X=0 Y=0 and complete the square

; Move to the next layer (Z=0.4mm)
G1 Z0.4 F1200

; Layer 2: Print the second layer
G1 X20 Y0 E5 ; Start new layer at X=20 Y=0 and extrude
G1 X20 Y20 E6 ; Continue to X=20 Y=20 and extrude
G1 X0 Y20 E7  ; Continue to X=0 Y=20 and extrude
G1 X0 Y0 E8   ; Close the layer at X=0 Y=0 and extrude

; Continue printing the remaining layers (Z=0.6mm, Z=0.8mm, etc.)
G1 Z0.6 F1200 ; Move to Z=0.6mm for the next layer
G1 X20 Y0 E9  ; Continue printing layer
G1 X20 Y20 E10 ; Continue printing layer
G1 X0 Y20 E11
G1 X0 Y0 E12

; Repeat the same pattern for all layers (until reaching Z=20mm)

; Final layer (Z=20mm)
G1 Z20 F1200 ; Move to the final layer height (Z=20mm)
G1 X20 Y0 E100 ; Print the final layer

; Finish printing
M104 S0      ; Turn off extruder
M140 S0      ; Turn off heated bed
M107         ; Turn off fan
G28          ; Home all axes

; End of G-code
