#!/usr/bin/env python3
"""Do four jacks, the 2x5 power header and the NOISE2 socket fit a 1U face of a given width? (standard library only)

    python3 hardware/tzdm-noise-1u/cad/width_study.py

The jacks stand in two facing columns of two, sleeve terminals inward. Header and socket are soldered on the front, so
their pads stay clear of the jack bodies. Three tests per width:

  copper   front only: pad copper and jack bodies with the clearances listed in FRONT
  drawn    front and rear as built: also the cable socket, the body of the chip socket and room to solder the tip pads
  packed   no clearance at all: header and socket on both sides of the jacks, or one above the other in one strip.
           More generous than any buildable board of this pattern: 7HP passes this test alone, with 0.06 mm to spare

The packed test covers this jack pattern only. It does not prove that no other arrangement exists.
"""
from __future__ import annotations

from pathlib import Path
import sys

sys.dont_write_bytecode = True
CAD = Path(__file__).resolve().parent
sys.path[:0] = [str(CAD), str(CAD.parents[1] / 'shared/gen')]
import layout as L  # noqa: E402
import model_geometry as G  # noqa: E402
import spec  # noqa: E402

# 6HP and 8HP: Doepfer's width table. 7HP and 9HP are not in it: the slot less the 0.34 that 8HP leaves.
FACES = {6: 30.00, 7: 35.22, 8: 40.30, 9: 45.38}
FACE_MARGIN = 0.15             # panel side edge to board
FRONT = {'copper to board edge, twice': 0.60, 'jack body to header copper': 0.25, 'jack body to socket copper': 0.25}
CABLE = 0.15                   # tolerance of the cable socket, which may not leave the module on the left
SOLDER = 0.20                  # tip pad copper to a plastic body beside it on the rear
BODY_EDGE = 0.05               # chip socket body to board edge
EPS = 1e-6


def span(footprint: str) -> tuple[float, float]:
    """Width and length of the pad copper."""
    boxes = [(p['at'], p['size']) for p in G.pads(footprint).values()]
    return tuple(max(a[i] + s[i] / 2 for a, s in boxes) - min(a[i] - s[i] / 2 for a, s in boxes) for i in (0, 1))


def main() -> int:
    bodies = [G.place(G.BODY, *j) for j in L.JACKS.values()]
    tips = [G.place(G.pad_shape('T'), *j) for j in L.JACKS.values()]
    left, right = min(b[1] for b in bodies), max(b[3] for b in bodies)
    block = right - left
    inset = right - max(t[1] + t[3] / 2 for t in tips)  # the tip pad ends this far inside the jack body
    (header, header_len), (socket, socket_len) = span(spec.PLAIN_FP), span(spec.SOCKET_FP)
    chip_side = SOLDER - inset + G.KP['width'] + BODY_EDGE + FACE_MARGIN
    copper = 2 * FACE_MARGIN + sum(FRONT.values()) + header + block + socket
    plain = CABLE + G.HP['socket_width'] / 2 + header / 2 + FRONT['jack body to header copper'] + block + chip_side
    shrouded = FACE_MARGIN + BODY_EDGE + G.SP['width'] + SOLDER - inset + block + chip_side
    s = G.pad_shape('S')
    column = G.BODY[4] - G.BODY[2]
    packed = 2 * column + (G.BODY[2] - s[2])            # two bodies and one sleeve pad between the columns
    beside = packed + header + socket
    stacked = packed + max(header_len, socket)          # header lying above the socket
    fits_stack = header + socket_len <= L.RAIL_OPENING
    spare_height = L.RAIL_OPENING - 2 * (G.BODY[3] - G.BODY[1]) - (s[3] - s[1])
    tight = min(beside, stacked) if fits_stack else beside
    print(f'Needed width: copper {copper:.2f}, drawn {plain:.2f}, drawn with the shrouded header {shrouded:.2f}, packed {tight:.2f} mm. '
          f'Above the jacks {spare_height:.2f} mm stay free, less than the {header:.2f} mm of the header.')
    ok = spare_height < header
    for hp, face in FACES.items():
        spare = {'copper': face - copper, 'drawn': face - plain, 'packed': face - tight, 'shrouded': face - shrouded}
        want = {'copper': hp >= 8, 'drawn': hp >= 8, 'packed': hp >= 7, 'shrouded': hp >= 9}
        good = all((spare[k] >= -EPS) == want[k] for k in want)
        ok &= good
        print(f'{"PASS" if good else "FAIL"} {hp}HP ({face:.2f}) {"fits" if want["drawn"] else "does not fit"}'
              f'{", also with a shrouded header" if want["shrouded"] else ""}: ' + ', '.join(f'{k} {v:+.2f}' for k, v in spare.items()))
    if L.PANEL_W != FACES[8] or abs(L.BOARD_X - FACE_MARGIN) > EPS:
        ok = False
        print(f'FAIL layout.py uses a {L.PANEL_W} panel, not 8HP')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
