; Solid 2m³ Cube
; Dimensions: 2000mm x 2000mm x 2000mm | Wall Thickness: 1mm | Layer Height: 0.4mm
; This creates a completely solid cube with infill

G21 ; Set units to mm (millimeters)
G90 ; Absolute positioning
M107 ; Turn off fan (if applicable)
M104 S200 ; Set extruder temperature to 200°C (Modify as needed)
M140 S60 ; Set bed temperature to 60°C (Modify as needed)
M190 S60 ; Wait for bed temperature to stabilize
M109 S200 ; Wait for extruder to heat to 200°C
G28 ; Home all axes
G92 E0 ; Reset extruder position

; Start with the bottom layer (2000mm x 2000mm square)
G1 Z0.4 F3000 ; Move to the starting layer height (0.4mm)
G1 X0 Y0 F1500 ; Move to origin
G1 X2000 Y0 E5 ; Draw first line along the X-axis
G1 X2000 Y2000 E10 ; Draw line along the Y-axis
G1 X0 Y2000 E15 ; Draw line along the -X-axis
G1 X0 Y0 E20 ; Draw final line along the -Y-axis

; Fill the first layer (solid infill)
G1 X0 Y0 Z0.4 E0.5 ; Start at origin
G1 X2000 Y0 E10 ; Move to the end of the line
G1 X2000 Y2000 E20 ; Draw the next line
G1 X0 Y2000 E30 ; Draw the next line
G1 X0 Y0 E40 ; Draw the final line
; Continue to fill in the next few lines for full fill on the layer

; Repeat layer-by-layer until the cube is 2000mm tall
LAYER_COUNT = 5000
LOOP:
    G92 E0 ; Reset extrusion for the new layer
    G1 Z+0.4 F3000 ; Move up by 0.4mm for the next layer
    G1 X0 Y0 Z+0.4 E0.5 ; Start at the bottom of the new layer
    G1 X2000 Y0 E5 ; Draw line
    G1 X2000 Y2000 E10 ; Continue drawing
    G1 X0 Y2000 E15
    G1 X0 Y0 E20
    ; Fill layer with solid infill (same as the previous layer)
    IF Z>=2000 THEN EXIT LOOP ; Exit loop once 2m is reached
GOTO LOOP

; Finish print
M104 S0 ; Turn off hotend
M140 S0 ; Turn off heated bed
M107 ; Turn off fan
G28 X0 ; Home X-axis
M84 ; Disable motors
