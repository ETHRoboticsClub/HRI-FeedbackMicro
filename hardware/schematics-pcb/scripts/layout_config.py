"""Shared settings for the layout scripts. Edit here, then re-run the scripts.

All coordinates are in mm, relative to the board's top-left corner (x right, y down).
"""

# ---------------------------------------------------------------- board
ORIGIN = (100.0, 100.0)      # where the board's top-left corner sits on the KiCad page
W, H = 60.0, 40.0            # board size
CORNER_R = 2.0
COPPER_LAYERS = 4            # F.Cu signal+GND pour, In1 GND plane, In2 signal/power, B.Cu signal+GND pour
PLANE_LAYERS = ['In1.Cu']    # solid GND plane: no signal tracks (autoroute marks it as a power layer)
MOUNTING_HOLES = []          # e.g. [(3.0, 37.0)] for M2 holes; keep them out of the antenna keep-out

# u-blox BMD-340 module (PCB antenna) at the top edge, antenna end facing out. Its footprint carries its own
# keep-out (no copper on any layer under the antenna); ANT_KEEPOUT mirrors it on the board so no part or pour
# goes there. Datasheet UBX-19033353 sec. 6.1: module on the board edge, nothing metal near the antenna.
ANTENNA_PART = 'U10'
MODULE_X = 49.0                                # module centre x; antenna keep-out spans +-8 mm around it
ANT_KEEPOUT = (MODULE_X - 8.0, 0.0, min(W, MODULE_X + 8.0), 4.8)   # x0, y0, x1, y1
ANT_PARTS = {'U10'}                            # parts allowed inside the keep-out

# ---------------------------------------------------------------- design rules (JLCPCB 4-layer capable, with margin)
RULES = dict(min_clearance=0.127, min_track=0.127, min_via=0.45, min_drill=0.2,
             copper_edge=0.3, hole_clearance=0.25,
             min_spokes=1)      # thermal spokes a GND pad needs to the pour (KiCad default 2)

# Net classes: track width / clearance / via. Patterns use KiCad wildcards.
NETCLASSES = {
    'Default':     dict(track=0.2, clearance=0.15, via=0.6, drill=0.3),
    'HighCurrent': dict(track=1.0, clearance=0.2, via=0.8, drill=0.4,   # servo rail: up to ~2.5 A peak
                        nets=['+5V', 'VBOOST_IN', 'BOOST_SW', 'VBAT', 'VBUS', 'VBUS_RAW']),
    'Power':       dict(track=0.5, clearance=0.2, via=0.6, drill=0.3,   # ERMs ~0.3 A, charger 1 A
                        nets=['VSYS', 'VUSB', 'ERM*_N']),
    'Supply':      dict(track=0.3, clearance=0.15, via=0.6, drill=0.3,  # 3.3 V logic rails, low current
                        nets=['+3V3']),
    'USB':         dict(track=0.3, clearance=0.15, via=0.6, drill=0.3, diff_width=0.3, diff_gap=0.15,
                        nets=['USB_DP', 'USB_DM']),
    'RF':          dict(track=0.3, clearance=0.2, via=0.6, drill=0.3,   # 50 ohm CPWG: VERIFY with JLCPCB impedance calculator
                        nets=['ANT_*']),          # unused with the BMD-340 (antenna is on the module)
}

# ---------------------------------------------------------------- draft placement
# Anchors: placed first. (x, y, rotation) or (x, y, 'edge-left'|'edge-right'|'edge-top'|'edge-bottom') for
# connectors that must face an edge (rotation is then chosen automatically so the mating side faces out).
ANCHORS = {
    # power entry, left side
    'J1':  (0.0, 20.0, 'edge-left'),     # USB-C, mouth out of the left edge
    'SW1': (0.0, 33.0, 'edge-left'),     # slide switch, actuator out of the left edge (FACING)
    'J20': (6.0, 5.0, 0),                # battery JST-PH vertical (plug from above)
    'F1':  (9.0, 15.5, 0),
    'U2':  (9.0, 25.0, 0),               # USB ESD
    'U5':  (14.0, 10.0, 0),              # charger (thermal vias under its pad)
    'U6':  (11.0, 32.0, 0),              # 3.3 V LDO
    # MCU module at the top edge, antenna up
    'U10': (MODULE_X, 0.0, 'edge-top'),
    'J30': (37.0, 22.0, 0),              # Tag-Connect SWD
    'S1':  (31.0, 36.0, 0),
    'S2':  (37.0, 36.0, 0),
    'D3':  (26.0, 36.5, 0),
    'J31': (18.0, 37.5, 0),              # 2x6 1.27 mm expansion header
    'J32': (44.0, 40.0, 'edge-bottom'),  # FSR (JST-SH)
    # ERM drivers: JST-SH connectors along the top edge, MOSFET under each
    'J6':  (14.5, 0.0, 'edge-top'), 'J8': (21.0, 0.0, 'edge-top'), 'J10': (27.5, 0.0, 'edge-top'), 'J12': (34.0, 0.0, 'edge-top'),
    'Q1':  (17.0, 9.5, 0), 'Q3': (22.5, 9.5, 0), 'Q5': (28.0, 9.5, 0), 'Q7': (34.0, 9.5, 0),
    # servo power: load switch -> boost -> bulk cap -> headers on the right edge
    'Q20': (44.0, 21.0, 0),
    'U7':  (49.0, 27.0, 0),
    'J3':  (60.0, 22.0, 'edge-right'),
    'J5':  (60.0, 32.5, 'edge-right'),
    'C11': (52.3, 35.6, 0),              # after J3/J5 so it doesn't push them
}

# Satellites: small parts that belong next to one specific pad (decoupling, feedback, etc.)
# ref: (anchor ref, anchor pad number)
SATELLITES = {
    # module: extra VCC decoupling, battery divider at AIN0, LED resistor
    'C51': ('U10', '17'), 'C50': ('U10', '17'),
    'R35': ('U10', '15'), 'R36': ('U10', '15'), 'C31': ('U10', '15'),
    'R56': ('D3', '2'), 'R55': ('J32', '2'), 'C65': ('J32', '2'),
    # charger
    'C4': ('U5', '13'), 'C5': ('U5', '10'), 'C6': ('U5', '2'), 'TP1': ('U5', '13'), 'TP2': ('U5', '10'),
    'TP3': ('J20', '1'),
    # LDO
    'C7': ('U6', '1'), 'C2': ('U6', '5'), 'C3': ('U6', '5'), 'R43': ('U6', '3'), 'TP4': ('U6', '5'),
    # ERM channels: gate resistor + pull-down at the gate, flyback diode + cap at the drain
    'R5': ('Q1', '1'), 'R9': ('Q1', '1'), 'D4': ('Q1', '3'), 'C13': ('Q1', '3'),
    'R10': ('Q3', '1'), 'R17': ('Q3', '1'), 'D6': ('Q3', '3'), 'C15': ('Q3', '3'),
    'R12': ('Q5', '1'), 'R19': ('Q5', '1'), 'D8': ('Q5', '3'), 'C17': ('Q5', '3'),
    'R14': ('Q7', '1'), 'R21': ('Q7', '1'), 'D16': ('Q7', '3'), 'C19': ('Q7', '3'),
    # USB protection
    'D1': ('F1', '2'),
    # boost
    'L20': ('U7', '2'), 'C32': ('U7', '7'), 'C33': ('U7', '7'), 'C34': ('U7', '3'), 'C35': ('U7', '3'), 'C36': ('U7', '3'),
    'R39': ('U7', '4'), 'R40': ('U7', '4'), 'TP5': ('U7', '3'),
    # servo headers
    'C40': ('J3', '2'), 'C41': ('J5', '2'), 'R4': ('J3', '1'), 'R7': ('J5', '1'),
}

# Nets too widespread to say where a part belongs (ignored when placing the remaining parts by connectivity)
SPREAD_NETS = {'GND', '+3V3', 'VSYS', 'VBAT', '+5V', 'VUSB'}

# ---------------------------------------------------------------- checks (used by check_layout.py)
# (part, anchor ref, anchor pad, max distance pad-to-pad in mm, why)
PROXIMITY = [
    ('C51', 'U10', '17', 3.0, 'module VCC decoupling'), ('C50', 'U10', '17', 5.0, 'module VCC bulk'),
    ('C4', 'U5', '13', 3.0, 'charger input cap'), ('C5', 'U5', '10', 3.0, 'charger OUT cap'),
    ('C6', 'U5', '2', 3.0, 'charger BAT cap'),
    ('C7', 'U6', '1', 3.0, 'LDO input cap'), ('C2', 'U6', '5', 3.0, 'LDO output cap'),
    ('C32', 'U7', '7', 3.0, 'boost input cap (hot loop)'), ('C34', 'U7', '3', 3.0, 'boost output cap (hot loop)'),
    ('L20', 'U7', '2', 3.5, 'boost inductor on SW (hot loop)'), ('R40', 'U7', '4', 4.0, 'feedback divider near FB'),
    ('U2', 'J1', 'A6', 8.0, 'ESD diode next to the USB connector'),
    ('D4', 'Q1', '3', 6.0, 'ERM1 flyback'), ('D6', 'Q3', '3', 6.0, 'ERM2 flyback'),
    ('D8', 'Q5', '3', 6.0, 'ERM3 flyback'), ('D16', 'Q7', '3', 6.0, 'ERM4 flyback'),
    ('C40', 'J3', '2', 4.0, 'servo 1 ceramic'), ('C41', 'J5', '2', 4.0, 'servo 2 ceramic'),
    ('C11', 'J5', '2', 15.0, 'servo bulk cap near the headers'),
]
EDGE_PARTS = ['J1', 'SW1', 'J6', 'J8', 'J10', 'J12', 'J3', 'J5', 'J32', 'U10']
FACING = {r: 'mouth' for r in ('J1', 'SW1', 'J6', 'J8', 'J10', 'J12', 'J32')}       # parts whose mating/actuator side must face out of the board
METAL_PARTS = ['J1', 'J20', 'SW1', 'C11', 'L20', 'J3', 'J5', 'J31', 'J6', 'J8', 'J10', 'J12']  # keep away from the antenna
METAL_MIN_MM = 5.0
# exposed pads that need thermal/ground vias: ref: (pad, minimum vias, what)
THERMAL_PADS = {'U5': ('17', 4, 'charger (up to ~1.5 W while charging; 1.6 mm pad fits 2x2 vias)')}
# DRC findings that are inherent to a vendor footprint (reported as warnings, not show-stoppers)
KNOWN_FOOTPRINT_ISSUES = {('hole_clearance', 'J1')}   # GCT USB4105: NPTH pegs close to the pads by design
TALL_PARTS = {'C11': 7.7, 'J1': 3.2, 'J20': 6.0}   # mm above board, for the enclosure

# ---------------------------------------------------------------- autorouting (autoroute.py)
# Net classes the autorouter leaves alone: route them by hand first (short, wide, RF without vias).
AUTOROUTE_SKIP = ['HighCurrent', 'Power', 'RF', 'USB']
AUTOROUTE_PASSES = 10
