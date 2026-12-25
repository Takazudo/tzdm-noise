"""Single geometry source of the tzdm-noise-1u board and panel (standard library only).

Front view in millimetres: origin at the panel's top-left corner, X right, Y down. Rotations are KiCad's. The jacks sit
on the front; every other part sits on the rear, where KiCad mirrors the local Y before it turns the part.
"""
from tracks import TRACKS, VIAS  # noqa: F401

VARIANT = 'tzdm-noise-1u'
REVISION = '0.1'

# Intellijel 1U technical specifications (as read for tzdm-ao): 39.65 face, screws 3.0 from the top and bottom edges,
# 22.5 between the rail lips.
PANEL_H = 39.65
RAIL_OPENING = 22.5
HP = 5.08
PANEL_W = 40.30           # 8HP in Doepfer's width table
SLOT_W = 8 * HP
# M3 slots, long side across the panel: https://tzdm.zudolab.dev/docs/architecture/panels/
# Top right and bottom left; logo and name use the other two corners.
FIX_L, FIX_D, FIX_X = 10.28, 3.2, 6.045
FIX = ((PANEL_W - FIX_X, 3.0), (FIX_X, PANEL_H - 3.0))

BOARD_W, BOARD_H = 40.00, 21.60
BOARD_X = (PANEL_W - BOARD_W) / 2
BOARD_Y = (PANEL_H - BOARD_H) / 2
BOARD = (BOARD_X, BOARD_Y, BOARD_X + BOARD_W, BOARD_Y + BOARD_H)

# The cable socket is the leftmost part. It is wider than the header, so it sets the header's distance from the edge.
HEADER_CX, HEADER_CY = 3.17, PANEL_H / 2

# The jack block of tzdm-b-mult-1u: two facing columns, sleeve terminals inward. The right column sits STAGGER lower
# so that the sleeve pads interleave.
COLUMN = 12.20
PITCH = 10.00
STAGGER = 2.10
_X = (11.54, 11.54 + COLUMN)
_Y = (PANEL_H - PITCH - STAGGER) / 2
JACKS = {
    'J1': (_X[0], _Y, 270.0),
    'J2': (_X[1], _Y + STAGGER, 90.0),
    'J3': (_X[0], _Y + PITCH, 270.0),
    'J4': (_X[1], _Y + PITCH + STAGGER, 90.0),
}
JACK_BORE_D = 7.0         # thread 6.0; the washer in front hides the rest: https://tzdm.zudolab.dev/docs/architecture/panels/

# Socket of NOISE2: as far right as its body allows. Pin 1 is the lower left pin, seen from the front.
SOCKET_CX, SOCKET_CY = 35.02, 14.66

# Header: pin 1 is the lower left pin, so that -12 V is at the bottom.
PARTS = {
    **JACKS,
    'P1': (HEADER_CX - 1.27, HEADER_CY + 5.08, 0.0),
    # power entry: +12 V along the top edge, -12 V at the bottom left
    'D1': (15.30, 10.90, 180.0),
    'F1': (20.25, 12.10, 270.0),
    'C1': (24.25, 28.15, 180.0),
    'D2': (10.05, 27.41, 0.0),
    'F2': (11.30, 23.26, 0.0),
    'C2': (14.95, 27.25, 270.0),
    # +5 V supply and noise chip, at the right
    'R1': (28.30, 28.00, 0.0),
    'C3': (30.75, 26.20, 90.0),
    'U3': (35.40, 27.70, 180.0),
    'C4': (37.70, 23.25, 0.0),
    'U1': (SOCKET_CX - 3.81, SOCKET_CY + 3.81, 0.0),
    'C5': (31.45, 21.98, 270.0),
    # WHITE: section A
    'R2': (27.70, 13.70, 180.0),
    'C6': (26.20, 11.20, 0.0),
    'C7': (25.45, 13.65, 270.0),
    'R3': (25.72, 16.10, 0.0),
    'R4': (23.10, 14.30, 0.0),
    'C16': (22.76, 15.95, 0.0),
    'R5': (23.70, 11.85, 90.0),
    'R13': (9.20, 11.30, 180.0),
    # PINK: section B
    'C8': (33.95, 21.23, 180.0),
    'R6': (29.70, 21.98, 270.0),
    'R7': (24.05, 23.85, 0.0),
    'C9': (24.80, 21.60, 270.0),
    'R8': (27.25, 23.70, 0.0),
    'R14': (27.00, 19.55, 90.0),
    # BLUE: section C, input from the PINK amplifier
    'C10': (20.70, 23.80, 180.0),
    'R9': (15.40, 21.15, 90.0),
    'R10': (13.70, 20.60, 90.0),
    'C11': (12.00, 20.45, 90.0),
    'R15': (8.70, 19.80, 270.0),
    # BROWN: section D, input from the WHITE amplifier
    'C12': (12.05, 14.40, 180.0),
    'R11': (10.80, 16.85, 270.0),
    'R12': (12.45, 17.15, 270.0),
    'C13': (13.95, 17.35, 270.0),
    'R16': (24.40, 25.85, 0.0),
    # op amp and its 100 nF capacitors
    'U2': (20.20, 20.05, 180.0),
    'C14': (25.14, 18.50, 90.0),
    'C15': (15.45, 17.95, 270.0),
}

GND_VIAS = [
    (18.70, 19.45), (0.80, 15.55), (0.80, 23.20), (0.80, 26.20), (0.80, 29.80), (0.95, 18.25),
    (2.90, 20.80), (2.90, 28.00), (3.35, 16.45), (3.50, 23.50), (5.30, 26.05), (5.60, 28.75),
    (5.75, 15.10), (5.75, 17.80), (5.90, 20.50), (7.85, 25.15), (8.60, 13.30), (8.30, 16.00),
    (8.30, 28.90), (8.75, 22.60), (8.90, 10.60), (10.10, 26.80), (10.85, 12.70), (11.90, 28.90),
    (13.55, 24.55), (14.45, 29.80), (15.05, 26.95), (16.40, 13.15), (16.40, 23.20), (17.15, 29.95),
    (17.75, 27.40), (18.65, 20.65), (18.95, 9.70), (19.85, 29.95), (20.75, 27.40), (22.70, 11.05),
    (22.95, 15.05), (23.90, 28.15), (24.05, 25.30), (25.10, 9.70), (25.85, 16.90), (26.90, 15.10),
    (26.90, 28.90), (27.95, 11.20), (28.10, 19.00), (29.00, 23.65), (29.45, 14.05), (29.90, 16.90),
    (29.90, 28.75), (30.20, 9.70), (30.65, 20.05), (30.80, 24.40), (32.30, 12.55), (32.45, 15.25),
    (32.45, 22.75), (32.60, 17.95), (32.90, 9.85), (34.25, 27.70), (35.00, 12.40), (35.00, 23.80),
    (35.30, 17.65), (35.45, 20.35), (35.60, 9.70), (35.75, 29.95), (35.90, 14.95), (37.70, 11.50),
    (38.00, 23.20), (38.15, 19.90), (38.45, 17.20), (39.20, 27.70), (39.35, 14.65),
]
POUR_INSET = 0.5
# Rear silkscreen: (text, x, y, angle). Letters are 1.0 high and SILK_WIDTH of that wide. A test point is the pad next to its label.
SILK_WIDTH = 0.8
SILK = [
    ('tzdm-noise', 19.55, 29.90, 0), ('1u', 12.60, 29.90, 0), (f'r{REVISION}', 11.20, 13.05, 0),
    ('WHITE', 8.65, 14.95, 90), ('PINK', 28.35, 11.05, 90), ('BLUE', 9.70, 25.01, 0), ('BROWN', 29.45, 29.60, 0),
    ('NOISE2', 31.95, 24.05, 0), ('1', 28.50, 18.30, 0),
    ('+5V', 37.70, 21.55, 0), ('VCC', 25.20, 29.90, 0), ('VEE', 17.55, 28.30, 0), ('GND', 20.50, 27.70, 0),
    ('+12 V', 2.90, 10.40, 0), ('1', 0.95, 27.00, 0), ('-12 V', 2.90, 28.58, 0), ('RED STRIPE', 5.05, 29.90, 0),
]
# The fab house clips silkscreen at solder mask openings and at the board edge. The header outline touches the J1 and
# J3 tip pads, and one side of the socket outline lies on the board edge.
RULES = '''(rule "header outline clipped at a jack pad" (condition "A.memberOfFootprint('P1') || B.memberOfFootprint('P1')")
  (constraint silk_clearance) (severity ignore))
(rule "socket outline clipped at the board edge" (condition "A.memberOfFootprint('U1') || B.memberOfFootprint('U1')")
  (constraint silk_clearance) (severity ignore))
(rule "sleeve pads: one spoke is enough on one face, the other face has more" (condition "A.Reference == 'J*' || B.Reference == 'J*'") (constraint min_resolved_spokes 1))
'''

BOARD_T = 1.6
PANEL_T = 1.5             # black anodised aluminium
