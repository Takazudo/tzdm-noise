"""Names and signal path printed on the panel. The positions come from layout.py; panel_art.py draws the rest."""
from __future__ import annotations

import layout as L
import panel_art as A

NAMES = {'J1': 'WHITE', 'J2': 'PINK', 'J3': 'BLUE', 'J4': 'BROWN'}
SOURCE, LEFT, RIGHT = (L.JACK_X, 88.0), 1.05, L.PANEL_W - 1.05     # one source, a lane at each side
Y = {r: y for r, (_, y, _) in L.JACKS.items()}
PANEL = A.Panel(
    'noise', L.PANEL_W, L.PANEL_H,
    [A.Part(r, 'out', x, y, NAMES[r], L.JACK_BORE_D) for r, (x, y, _) in L.JACKS.items()],
    [[SOURCE, 'J4'], [SOURCE, (LEFT, 80.0), (LEFT, Y['J3']), 'J3'], [(LEFT, Y['J3']), (LEFT, Y['J1']), 'J1'], [SOURCE, (RIGHT, 80.0), (RIGHT, Y['J2']), 'J2']])
