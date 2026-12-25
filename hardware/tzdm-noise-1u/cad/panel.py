"""Names and signal path printed on the panel. The positions come from layout.py; panel_art.py draws the rest."""
from __future__ import annotations

import layout as L
import panel_art as A

NAMES = {'J1': 'WHITE', 'J2': 'PINK', 'J3': 'BLUE', 'J4': 'BROWN'}
MID, LANE = L.PANEL_H / 2, sum(L._X) / 2    # the source at the right, the lane between the two columns
Y = {r: y for r, (_, y, _) in L.JACKS.items()}
PANEL = A.Panel(
    'noise', L.PANEL_W, L.PANEL_H,
    [A.Part(r, 'out', x, y, NAMES[r], L.JACK_BORE_D, dy=5.6 if y > MID else -5.6) for r, (x, y, _) in L.JACKS.items()],      # names outside the rows
    [[(33.5, MID), (LANE, MID)], ['J1', (LANE, Y['J1']), (LANE, Y['J4']), 'J4'], [(LANE, Y['J2']), 'J2'], [(LANE, Y['J3']), 'J3']], foot_line=True)
