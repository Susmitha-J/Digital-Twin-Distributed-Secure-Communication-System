; G-code for 3D Printer Stick (20mm x 100mm)

; Initialization
G21         ; Set units to millimeters
G90         ; Use absolute positioning
M107        ; Turn off fan

; Home all axes
G28         ; Home all axes
G92 E0      ; Reset extruder position

; Set temperatures (Modify as needed)
M104 S200   ; Set extruder temperature to 200°C (PLA)
M140 S60    ; Set bed temperature to 60°C
M190 S60    ; Wait for bed to reach 60°C
M109 S200   ; Wait for extruder to reach 200°C

; Begin printing the stick
G1 Z0.2 F1200    ; Move to starting height (0.2mm)
G1 X10 Y10 F1500 ; Move to start position (10, 10)

; Extrude the base layer
G1 E1 F150      ; Start extruding
G1 X20 Y10 E2   ; Move along X-axis while extruding
G1 X20 Y20 E4   ; Move along Y-axis while extruding
G1 X10 Y20 E6   ; Move along X-axis while extruding
G1 X10 Y10 E8   ; Close the square layer

; Build the cylindrical shape
G1 X10 Y10 Z0.4 F1200   ; Raise a bit for the next layer
G1 E1 F150              ; Extrude again
G1 X20 Y10 E3           ; Extrude while moving
G1 X20 Y20 E5
G1 X10 Y20 E7
G1 X10 Y10 E9

; Repeat the extrusion process for each layer (more layers are added)
; (The following will loop for a 100mm tall stick)
G1 Z0.6 F1200   ; Raise to next layer
G1 X10 Y10 E11
G1 X20 Y10 E13
G1 X20 Y20 E15
G1 X10 Y20 E17

; Continue until the stick is 100mm tall (Z position reaches 100)
; Add layers until Z=100mm. This is a simplification; you'd repeat similar commands for each layer

; End of printing
G1 Z100 F1200      ; Move to the top of the object (100mm height)
G1 E0 F150         ; Stop extrusion
M104 S0            ; Turn off extruder
M140 S0            ; Turn off heated bed
M107               ; Turn off cooling fan
G28                ; Home all axes
M84                ; Disable motors

; End G-code

