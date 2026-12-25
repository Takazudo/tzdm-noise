"""Geometry of the 3U board and panel: the only maintained source. Standard library only.

Front-view panel millimetres, X right, Y down, origin at the top left corner of the panel. Rear parts and tracks are
therefore given as seen through the board.
"""
from __future__ import annotations

VARIANT = 'tzdm-noise-3u'
REVISION = 'r1'

# Panel height and slot Y: Doepfer A-100 construction details (https://doepfer.de/a100_man/a100m_e.htm).
# Its width table has no 3HP row, so 14.90 on the 15.24 pitch is a project choice (as tzdm-b-mult-3u).
HP = 3
HP_PITCH = 5.08
PANEL_W, PANEL_H = 14.90, 128.50
PANEL_T = 1.5                       # black anodised aluminium: https://tzdm.zudolab.dev/docs/architecture/panels/
FIX_L, FIX_D = 5.2, 3.2             # M3 slots, long side across the panel
FIX = {'H1': (11.395, 3.0), 'H2': (3.505, 125.5)}   # top right and bottom left; logo and name use the other two corners
JACK_BORE_D = 7.0                   # thread 6.0; the washer in front hides the rest: https://tzdm.zudolab.dev/docs/architecture/panels/

BOARD_T = 1.6
BOARD_W, BOARD_H = 14.5, 109.8      # 110 is the project height limit; 0.2 is left for the routed edge
BOARD_X = ((PANEL_W - BOARD_W) / 2, (PANEL_W + BOARD_W) / 2)
BOARD_Y = ((PANEL_H - BOARD_H) / 2, (PANEL_H + BOARD_H) / 2)

JACK_X = PANEL_W / 2
JACK_Y0 = 17.07
JACK_PITCH = 13.90                  # 13.68 is the tightest; the parts below leave room for this much
# reference: (x, y, KiCad rotation); rotation 0 has the sleeve pad up
JACKS = {f'J{i + 1}': (JACK_X, round(JACK_Y0 + JACK_PITCH * i, 3), 0.0) for i in range(4)}
TIP = 4.5                           # tip pad below the jack axis

SOCKET_X, SOCKET_Y = 5.63, 86.38    # middle of the NOISE2 socket, pin 1 at the top right
HEADER_X, HEADER_Y = 4.98, 108.65   # middle of the power header, pins 1-2 (-12 V) at the bottom

F, B = 'F.Cu', 'B.Cu'
GND = 'GND'

_tip = lambda n: round(JACKS[f'J{n}'][1] + TIP, 3)
PARTS = {
    'P1': (HEADER_X - 1.27, HEADER_Y + 5.08, 0),
    'U1': (SOCKET_X + 3.81, SOCKET_Y - 3.81, 180),
    # Output resistors at their jack tips
    'R13': (11.6, _tip(1), 180), 'R14': (3.3, _tip(2), 0), 'R15': (3.3, _tip(3), 0), 'R16': (11.6, _tip(4), 180),
    # Op amp: pins 1-7 (WHITE, PINK) face the socket, 8-14 (BLUE, BROWN) face the jacks
    'U2': (7.45, 70.65, 90), 'C14': (7.45, 76.0, 270), 'C15': (7.1, 66.05, 0),
    'C16': (10.3, 75.3, 180), 'R4': (10.3, 76.8, 180), 'R5': (12.1, 78.3, 0), 'R3': (9.13, 78.3, 0), 'C7': (9.0, 79.8, 180),
    'C9': (4.6, 75.3, 0), 'R7': (4.6, 76.8, 0), 'R8': (2.8, 78.3, 180), 'R6': (5.77, 78.3, 180), 'C8': (5.9, 79.8, 0),
    'C11': (2.8, 67.0, 0), 'R10': (2.8, 68.5, 0), 'R9': (2.8, 70.0, 0), 'C10': (2.8, 71.5, 180),
    'C13': (12.1, 67.0, 180), 'R12': (12.1, 68.5, 180), 'R11': (12.1, 70.0, 180), 'C12': (12.1, 71.5, 0),
    # NOISE2: decoupling at pin 1, WHITE low-pass at pin 3
    'C5': (12.25, 83.35, 270), 'R2': (12.25, 86.82, 90), 'C6': (13.73, 86.78, 270), 'C4': (13.4, 90.7, 270),
    # +5 V regulator and power entry
    'U3': (4.3, 95.1, 0), 'R1': (9.05, 93.7, 270), 'C3': (9.05, 96.66, 270),
    'C1': (11.0, 95.6, 270), 'F1': (13.4, 95.6, 90), 'D1': (12.8, 101.9, 270),
    'D2': (12.8, 115.4, 90), 'F2': (12.9, 108.65, 90), 'C2': (10.6, 57.2, 270),
}


def positions() -> dict[str, tuple[float, float, float]]:
    return dict(JACKS) | PARTS


SIGNAL, RAIL, WIDE, POWER = 0.25, 0.3, 0.5, 0.8


def _colour_copper(pre, post, side):
    """Copper around one side of the op amp. The sides mirror each other at the jack axis: pre is PINK or WHITE at
    pins 1-7, post is BLUE or BROWN at pins 8-14."""
    x = lambda v: round(v if side < 0 else 2 * JACK_X - v, 4)
    n = lambda net: f'/noise/{net}'
    path = lambda net, width, *points: (n(net), B, width, [(x(a), b) for a, b in points])
    top = _tip(4) + 2.41
    tracks = [
        # Amplifier input, loop and gain resistor, between the op amp and the socket
        path(f'{pre}_IN', SIGNAL, (6.8, 73.51), (6.8, 74.4), (6.59, 74.7), (6.59, 78.3), (6.675, 79.8)),
        path(f'{pre}_FB', SIGNAL, (6.15, 73.51), (6.15, 74.5), (5.375, 75.3), (5.425, 76.8), (4.95, 77.4), (4.2, 77.55), (3.625, 78.05), (3.625, 78.3)),
        path(f'{pre}_DRV', SIGNAL, (5.5, 73.51), (5.5, 74.2), (4.9, 74.5), (3.825, 75.3), (3.775, 76.8)),
        path(f'{pre}_DRV', SIGNAL, (5.5, 73.51), (4.9, 72.9), (3.575, 71.5)),
        # Inverting amplifier, beside the op amp
        path(f'{post}_FB', SIGNAL, (6.15, 67.79), (6.15, 69.0), (5.3, 69.85), (3.625, 70.0), (3.625, 68.5), (3.575, 67.0)),
        path(f'{post}_IN', SIGNAL, (1.975, 70.0), (2.025, 71.5)),
        path(f'{post}_DRV', SIGNAL, (5.5, 67.79), (5.5, 66.7), (4.9, top), (2.7, top), (2.025, 67.0), (1.975, 68.5)),
    ]
    vias = [(GND, x(0.95), 78.3), (GND, x(3.9), 79.5)]
    tracks += [(GND, B, RAIL, [(x(1.975), 78.3), (x(0.95), 78.3)]), (GND, B, RAIL, [(x(4.945), 78.3), (x(4.4), 79.0), (x(3.9), 79.5)])]
    return tracks, vias


def copper():
    """(tracks, vias) of the whole board. Tracks: (net, layer, width, points). Vias: (net, x, y)."""
    n, pwr, reg = (lambda net: f'/noise/{net}'), (lambda net: f'/power-shrouded/{net}'), '/supply-5v/REG_IN'
    left, right, top, bottom = HEADER_X - 1.27, HEADER_X + 1.27, HEADER_Y - 5.08, HEADER_Y + 5.08
    tracks = [
        # Power entry
        (pwr('POS_RAW'), B, POWER, [(left, top), (right, top), (12.8, 103.9)]),
        (pwr('POS_D'), B, POWER, [(12.8, 99.9), (13.4, 97.06)]),
        ('VCC', B, WIDE, [(13.4, 94.14), (11.0, 94.125), (10.3, 94.125), (9.05, 92.875)]),
        (pwr('NEG_RAW'), B, POWER, [(left, bottom), (right, bottom), (9.96, 117.4), (12.8, 117.4)]),
        (pwr('NEG_D'), B, POWER, [(12.8, 113.4), (12.9, 110.11)]),
        ('VEE', B, WIDE, [(12.9, 107.19), (11.5, 107.19)]),
        # +5 V: the filter, the regulator, then under the chip socket to pin 1
        (reg, B, 0.4, [(9.05, 94.525), (9.05, 95.925), (8.3, 96.5), (6.775, 97.005)]),
        ('+5V', B, 0.4, [(1.825, 97.005), (3.6, 97.005), (4.3, 96.3), (4.3, 92.22), (7.6, 88.92), (7.6, 84.41), (9.44, 82.57), (12.25, 82.575)]),
        ('+5V', B, 0.4, [(7.6, 88.92), (12.0, 88.92), (13.4, 89.225)]),
        # Rails to the op amp
        ('VCC', B, 0.4, [(9.05, 92.875), (8.45, 92.4)]),
        ('VCC', F, 0.4, [(8.45, 92.4), (5.6, 89.55), (5.6, 73.2), (6.8, 72.0), (JACK_X, 72.0)]),
        ('VCC', B, RAIL, [(JACK_X, 72.0), (JACK_X, 75.225)]),
        ('VEE', F, 0.4, [(11.5, 107.19), (10.75, 106.44), (10.75, 81.2), (9.6, 80.05), (9.6, 60.9), (10.6, 59.9)]),
        ('VEE', B, WIDE, [(10.6, 59.9), (10.6, 58.675)]),
        ('VEE', F, 0.4, [(9.6, 70.0), (8.9, 69.3), (JACK_X, 69.3)]),
        ('VEE', B, RAIL, [(JACK_X, 69.3), (JACK_X, 67.0), (7.875, 66.05)]),
        # Chip outputs
        (n('WHITE_RAW'), B, SIGNAL, [(9.44, 87.65), (12.25, 87.645)]),
        (n('WHITE_LP'), B, SIGNAL, [(12.25, 85.995), (13.73, 86.005)]),
        (n('WHITE_LP'), B, SIGNAL, [(13.2, 86.0), (13.2, 81.4), (12.3, 80.5), (10.475, 80.5), (9.775, 79.8)]),
        (n('PINK_RAW'), B, SIGNAL, [(1.82, 85.11), (3.1, 83.83), (3.1, 81.825), (5.125, 79.8)]),
        # Amplifier outputs to the resistors at the jacks
        (n('BROWN_DRV'), B, SIGNAL, [(12.875, 67.0), (13.0625, 66.7), (13.0625, _tip(4))]),
        (n('BLUE_DRV'), B, SIGNAL, [(2.025, 67.0), (1.8375, 66.7), (1.8375, _tip(3))]),
        (n('PINK_DRV'), B, SIGNAL, [(3.825, 75.3), (1.35, 75.3), (0.75, 74.7), (0.75, _tip(2) + 1.0875), (1.8375, _tip(2))]),
        (n('WHITE_DRV'), B, SIGNAL, [(11.075, 75.3), (13.55, 75.3), (14.15, 74.7), (14.15, _tip(1) + 1.0875), (13.0625, _tip(1))]),
        *((n(f'{c}_OUT'), B, RAIL, [(x, _tip(i)), (JACK_X, _tip(i))]) for i, c, x in
          ((1, 'WHITE', 10.1375), (2, 'PINK', 4.7625), (3, 'BLUE', 4.7625), (4, 'BROWN', 10.1375))),
        # Ground at the supply capacitors and the op amp
        (GND, B, SIGNAL, [(6.8, 67.79), (6.8, 66.8), (6.325, 66.05)]),
        (GND, B, RAIL, [(6.325, 66.05), (5.95, 65.2)]),
        (GND, B, SIGNAL, [(8.1, 67.79), (8.1, 70.2)]),
        (GND, B, WIDE, [(JACK_X, 76.775), (JACK_X, 77.7)]),
        (GND, B, WIDE, [(12.25, 84.125), (12.25, 85.085)]),
        (GND, B, RAIL, [(13.73, 87.555), (13.15, 88.1)]),
        (GND, B, WIDE, [(13.4, 92.175), (12.1, 92.2)]),
        (GND, B, WIDE, [(11.0, 97.075), (11.6, 98.2)]),
        (GND, B, WIDE, [(9.05, 97.475), (9.95, 97.9)]),
        (GND, B, WIDE, [(10.6, 55.725), (12.2, 55.725)]),
        (GND, B, SIGNAL, [(6.8, 67.79), (6.8, 70.2)]),
        *((GND, B, WIDE, [(1.825, y), (3.2, 95.1)]) for y in (94.465, 95.735)),
        *((GND, B, WIDE, [(6.775, y), (5.4, 95.1)]) for y in (94.465, 95.735)),
    ]
    vias = [('VCC', 8.45, 92.4), ('VCC', JACK_X, 72.0), ('VEE', 11.5, 107.19), ('VEE', 10.6, 59.9), ('VEE', JACK_X, 69.3),
            *((GND, x, y) for x, y in ((5.95, 65.2), (8.1, 70.2), (JACK_X, 77.7), (12.25, 85.085), (13.15, 88.1), (12.1, 92.2),
                                       (11.6, 98.2), (9.95, 97.9), (12.2, 55.725), (6.8, 70.2), (3.2, 95.1), (5.4, 95.1)))]
    for names in (('PINK', 'BLUE', -1), ('WHITE', 'BROWN', 1)):
        t, v = _colour_copper(*names)
        tracks += t
        vias += v
    return tracks, vias + [(GND, x, y) for x, y in STITCH]


# Extra ground vias, (x, y).
STITCH = [
    (0.95, 10.2), (5.35, 10.2), (9.75, 10.2), (13.75, 11.8), (0.95, 14.6), (5.35, 14.6), (9.75, 14.6),
    (13.75, 16.2), (6.95, 18.6), (0.95, 19), (11.35, 19.8), (4.15, 21.8), (9.35, 23.8), (0.95, 24.6),
    (13.35, 25.4), (4.95, 26.2), (9.35, 28.2), (0.95, 29), (13.35, 29.8), (4.95, 30.6), (8.95, 32.6),
    (0.95, 33.4), (12.95, 34.2), (3.35, 37), (8.95, 37), (13.35, 38.6), (6.15, 40.2), (1.75, 41),
    (10.15, 41.8), (4.55, 44.2), (13.35, 44.6), (8.55, 45.8), (1.75, 47.4), (11.75, 48.6), (5.75, 51),
    (9.75, 52.6), (2.55, 55), (6.55, 57), (12.95, 58.2), (4.15, 61), (8.55, 61), (11.75, 63.8),
    (2.55, 65), (1.75, 72.6), (11.35, 72.6), (0.95, 81), (6.55, 81), (3.75, 84.2), (8.55, 86.2),
    (2.95, 88.6), (7.75, 90.6), (11.75, 95.4), (3.35, 97.8), (7.35, 99.4), (0.95, 101.4), (11.75, 101.8),
    (4.95, 104.6), (9.35, 105.4), (0.95, 106.2), (12.15, 108.6), (4.95, 109.4), (0.95, 111), (8.95, 111.4),
    (4.95, 115), (11.75, 115.4), (0.95, 116.6), (8.15, 117.8),
]

POUR_INSET = 0.4
