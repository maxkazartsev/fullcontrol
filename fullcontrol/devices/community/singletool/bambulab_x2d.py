from fullcontrol.gcode import Printer, Extruder, ManualGcode, Buildplate, Hotend, Fan
import fullcontrol.devices.community.singletool.base_settings as base_settings

# Bambu Lab X2D - single-material printing with the MAIN (left, direct-drive) nozzle
#
# the starting procedure is a simplified version of Bambu Studio's official X2D machine_start_gcode
# (resources/profiles/BBL/machine/Bambu Lab X2D 0.4 nozzle template machine_start_gcode.json, 2026/10/20)
# with all slicer template variables replaced by FullControl initialization_data values
#
# what is deliberately NOT included (compared to the official start gcode):
#   - AMS / filament switching (load filament into the main nozzle from the printer screen before printing)
#   - flow-dynamics (pressure advance) calibration, nozzle xy-offset calibration, mech-mode sweep, timelapse
#   - the second (right, bowden) nozzle is never selected
#
# bed: 256 x 256 mm (main nozzle reaches the full bed), max height 260 mm
#
# extra initialization_data keys understood by this printer (in addition to base_settings):
#   'bed_type': 'textured' (default) or 'smooth' - sets the z-trim used by Bambu Studio for each plate type
#   'abl_area': [x_min, y_min, x_max, y_max] - bed area for auto bed levelling (default: whole bed)
#               pass the bounding box of your design to make levelling faster
#   'purge_line': True (default) - print two purge lines at the front edge of the bed before the design


def set_up(user_overrides: dict):
    ''' set up the starting and ending procedures for the Bambu Lab X2D
    '''

    # overrides for this specific printer relative those defined in base_settings.py
    printer_overrides = {
        "print_speed": 6000,
        "travel_speed": 24000,
        "nozzle_temp": 220,
        "bed_temp": 55,
        "extrusion_width": 0.45,
        "primer": "travel",
        "bed_type": "textured",
        "abl_area": [0, 0, 256, 256],
        "purge_line": True,
        "printer_command_list": {
            "home": "G28 ; home axes",
            "retract": "G1 E-0.8 F1800 ; retract",
            "unretract": "G1 E0.8 F1800 ; unretract",
            "absolute_coords": "G90 ; absolute coordinates",
            "relative_coords": "G91 ; relative coordinates",
            "units_mm": "G21 ; set units to millimeters"
        }
    }
    # update default initialization settings with printer-specific overrides and user-defined overrides
    initialization_data = {**base_settings.default_initial_settings, **printer_overrides}
    initialization_data = {**initialization_data, **user_overrides}

    bed_temp = initialization_data["bed_temp"]
    nozzle_temp = initialization_data["nozzle_temp"]
    x_min, y_min, x_max, y_max = initialization_data["abl_area"]
    x_min, y_min = max(0, x_min), max(0, y_min)
    x_max, y_max = min(256, x_max), min(256, y_max)

    # z-trim values from the official start gcode (depend on bed type and bed temperature)
    if initialization_data["bed_type"] == "textured":
        z_trim = -0.003 if bed_temp > 70 else 0.002
    else:
        z_trim = 0.017 if bed_temp > 70 else 0.022

    starting_procedure_steps = []
    starting_procedure_steps.append(ManualGcode(
        text='; Time to print!!!!!\n; GCode created with FullControl - tell us what you\'re printing!\n; info@fullcontrol.xyz or tag FullControlXYZ on Twitter/Instagram/LinkedIn/Reddit/TikTok \n'))
    starting_procedure_steps.append(ManualGcode(
        text='; Bambu Lab X2D: prints with the MAIN (left, direct-drive) nozzle. Load filament into it from the printer screen before starting.\n'
             '; No AMS filament switching or automatic calibrations are performed by this gcode.\n'))
    starting_procedure_steps.append(Buildplate(temp=bed_temp, wait=False))
    starting_procedure_steps.append(Hotend(temp=140, wait=False))
    starting_procedure_steps.append(ManualGcode(text='''M993 A0 B0 C0 ; nozzle cam detection not allowed
M400
;===== avoid end stop =====
G91
G380 S2 Z22 F1200
G380 S2 Z-12 F1200
G90
;===== reset machine status =====
M204 S10000
G90
M17 D ; reset motor current to default
M960 S5 P1 ; turn on logo lamp
M220 S100 ; reset feedrate
M221 S100 ; reset flowrate
M73.2 R1.0 ; reset left time magnitude
G29.1 Z0 ; clear z-trim value first
M982.2 S1 ; turn on cog noise reduction
;===== airduct in cooling mode (PLA/PETG/TPU) =====
M145 P0
M106 P2 S102 ; auxiliary fan
M106 P10 S102 ; chamber fan
G29.2 S0 ; avoid invalid abl data
;===== homing =====
G28 X T300 R
G150.1 F8000 ; wipe mouth to avoid filament stick to heatbed
G150.3
G90
M83
G1 Y128 F30000
G1 X128
G28 Z P0 T400
M400
M211 X0 Y0 Z0 ; turn off soft endstop
M975 S1 ; turn on input shaping'''))
    starting_procedure_steps.append(Buildplate(temp=bed_temp, wait=True))
    starting_procedure_steps.append(Hotend(temp=140, wait=True))
    starting_procedure_steps.append(ManualGcode(text=f''';===== z offset calibration =====
G383 O0 M1 T140
M400
;===== bed levelling =====
G90
M83
G0 Y200 F18000
G29 A1 X{x_min:.1f} Y{y_min:.1f} I{x_max - x_min:.1f} J{y_max - y_min:.1f} R
M400
G29.2 S1 ; turn on abl compensation
;===== heat nozzle at the waste chute, then wipe =====
G150.3 ; move to garbage can to wait for temp'''))
    starting_procedure_steps.append(Hotend(temp=nozzle_temp, wait=True))
    starting_procedure_steps.append(ManualGcode(text=f'''G150.1 F8000 ; wipe nozzle
G91
G1 Z6 F1200
G90
G29.1 Z{z_trim} ; z-trim for {initialization_data["bed_type"]} plate (values from the official start gcode)
G29.2 S1 ; ensure z compensation is on
M106 S0 ; part fan off for the first layer'''))
    starting_procedure_steps.append(Printer(travel_speed=initialization_data["travel_speed"]))
    starting_procedure_steps.append(Extruder(relative_gcode=initialization_data["relative_e"]))
    if initialization_data["purge_line"]:
        starting_procedure_steps.append(ManualGcode(text=''';===== purge line =====
G0 X20 Y1.5 Z0.8 F24000
G0 Z0.3 F1200
G1 E3 F300 ; prime
G1 X130 E9 F3000
G1 Y3 E0.3 F3000
G1 X20 E7 F4500
G1 E-0.8 F1800 ; retract
G0 Z1 F1200
G1 E0.8 F1800 ; unretract'''))
    starting_procedure_steps.append(Fan(speed_percent=initialization_data["fan_percent"]))
    starting_procedure_steps.append(ManualGcode(
        text='M220 S' + str(initialization_data["print_speed_percent"])+' ; set speed factor override percentage'))
    starting_procedure_steps.append(ManualGcode(
        text='M221 S' + str(initialization_data["material_flow_percent"])+' ; set extrude factor override percentage'))
    starting_procedure_steps.append(ManualGcode(text=';-----\n; END OF STARTING PROCEDURE\n;-----\n'))

    ending_procedure_steps = []
    ending_procedure_steps.append(ManualGcode(text='\n;-----\n; START OF ENDING PROCEDURE\n;-----'))
    ending_procedure_steps.append(ManualGcode(text='''M400 ; wait for buffer to clear
M83
G1 E-0.8 F1800 ; retract
M211 Z1
G91
G1 Z10 F900 ; lower bed a little
G90
M140 S0 ; turn off bed
M141 S0 ; turn off chamber heating
M106 S0 ; turn off fan
M106 P2 S0 ; turn off remote part cooling fan
M106 P3 S0 ; turn off chamber cooling fan
M106 P10 S0 ; turn off remote part1 cooling fan
M104 S0 T0 ; turn off hotend
M104 S0 T1 ; turn off hotend
M400
M17 S
M17 Z0.4 ; lower z motor current to reduce impact if there is something in the bottom
G91
G1 Z60 F600 ; lower bed to make removal easy
G90
M400 P100
M17 R ; restore z current
M220 S100 ; reset feedrate magnitude
M201.2 K1.0 ; reset acc magnitude
M73.2 R1.0 ; reset left time magnitude
M1015.3 S0 ; disable clog detect
M1015.4 S0 K0 ; disable air printing detect
M400
M18 ; disable steppers'''))

    initialization_data['starting_procedure_steps'] = starting_procedure_steps
    initialization_data['ending_procedure_steps'] = ending_procedure_steps

    return initialization_data
