; Large 1m³ Cube - Skeleton
; Dimensions: 1000mm x 1000mm x 1000mm | Layer Height: 0.4mm

G21 ; Set units to mm
G90 ; Absolute positioning
M107 ; Fan off
M104 S200 ; Set extruder temp to 200°C
M140 S60 ; Set bed temp to 60°C
M190 S60 ; Wait for bed temp
M109 S200 ; Wait for extruder temp
G28 ; Home all axes
G92 E0 ; Reset extrusion
G1 Z0.4 F3000 ; Move to start height

; Base Layer (Bottom Square)
G1 X0 Y0 F1500
G1 X1000 Y0 E5
G1 X1000 Y1000 E10
G1 X0 Y1000 E15
G1 X0 Y0 E20

; Start Loop for Layer-by-Layer Printing
M106 S255 ; Fan on

G92 E0 ; Reset extrusion
G1 Z0.8 ; Move up

; Print all layers up to 1000mm height
LAYER_COUNT = 2500
LOOP:
    G1 X0 Y0 E0.1
    G1 X1000 Y0 E5
    G1 X1000 Y1000 E10
    G1 X0 Y1000 E15
    G1 X0 Y0 E20
    G1 Z+0.4 ; Move up by 0.4mm
    IF Z>=1000 THEN EXIT LOOP
GOTO LOOP

; Finish Print
M104 S0 ; Turn off hotend
M140 S0 ; Turn off bed
M107 ; Fan off
G28 X0 ; Home X
M84 ; Disable motors
