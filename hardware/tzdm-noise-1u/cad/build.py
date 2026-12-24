#!/usr/bin/env python3
"""Write every generated 1U file from layout.py and tracks.py (KiCad's python + trimesh).

    /usr/bin/python3 hardware/tzdm-noise-1u/cad/build.py

The output tree is the checkout this file sits in, so test/check_board.py can rebuild in a temporary copy.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import sys

import pcbnew

sys.dont_write_bytecode = True
CAD = Path(__file__).resolve().parent
ROOT = CAD.parents[2]
sys.path[:0] = [str(CAD), str(ROOT / 'hardware/shared/gen'), str(ROOT / 'hardware/shared/panel')]
import board_tools as T  # noqa: E402
import exports as X  # noqa: E402
import layout as L  # noqa: E402
import model_geometry as G  # noqa: E402
import panel_art as A  # noqa: E402
from panel import PANEL as FACE  # noqa: E402

BOARD, PANEL = CAD / f'{L.VARIANT}.kicad_pcb', CAD / f'{L.VARIANT}-panel.kicad_pcb'


def board() -> None:
    b = T.new_board(L.BOARD_T, L.VARIANT, L.REVISION)
    T.place_parts(b, L.VARIANT, L.PARTS)
    x0, y0, x1, y1 = L.BOARD
    T.outline(b, x0, y0, x1, y1)
    for net, layer, width, points in L.TRACKS:
        T.track(b, net, points, {'F': pcbnew.F_Cu, 'B': pcbnew.B_Cu}[layer], width)
    for net, x, y in [*L.VIAS, *((T.spec.GND, *v) for v in L.GND_VIAS)]:
        T.via(b, net, x, y)
    d = L.POUR_INSET
    T.gnd_pour(b, x0 + d, y0 + d, x1 - d, y1 - d)
    for value, x, y, angle in L.SILK:
        T.text(b, value, x, y, angle=angle)
    for item in b.GetDrawings():
        if item.GetClass() == 'PCB_TEXT':
            item.SetTextWidth(T.mm(L.SILK_WIDTH))
    T.save(b, BOARD, L.RULES + T.INTERLOCKED_JACKS)


def panel() -> None:
    if faults := A.check(FACE):
        raise SystemExit('FAIL panel print: ' + '; '.join(faults))
    b = T.new_board(L.PANEL_T, f'{L.VARIANT} panel', L.REVISION)
    T.outline(b, 0, 0, L.PANEL_W, L.PANEL_H)
    A.screws_on(b, FACE)
    A.print_on(b, FACE)
    for ref, (x, y, _) in L.JACKS.items():
        T.npth(b, f'B_{ref}', x, y, L.JACK_BORE_D, ref)
    T.panel_project(PANEL.with_suffix('.kicad_pro'))
    T.save(b, PANEL, None)


def panel_drawing(out: Path, scale=10) -> None:
    """Dimensioned front view of the mechanical panel."""
    n = lambda v: f'{v:.3f}'.rstrip('0').rstrip('.')
    ox, oy, w, h = 24.0, 10.0, L.PANEL_W, L.PANEL_H
    items = [f'<rect x="{n(ox)}" y="{n(oy)}" width="{n(w)}" height="{n(h)}"/>']
    holes = [('slot', x, y, L.FIX_D) for x, y in L.FIX] + [(r, x, y, L.JACK_BORE_D) for r, (x, y, _) in L.JACKS.items()]
    for name, x, y, d in holes:
        long = L.FIX_L if name == 'slot' else d
        items += [f'<rect x="{n(ox + x - long / 2)}" y="{n(oy + y - d / 2)}" width="{n(long)}" height="{n(d)}" rx="{n(d / 2)}"/>',
                  f'<path d="M{n(ox + x - 1)} {n(oy + y)}h2M{n(ox + x)} {n(oy + y - 1)}v2"/>']
        if name != 'slot':
            items.append(f'<text x="{n(ox + x)}" y="{n(oy + y - 1.3)}" class="mid">{name}</text>')
        left = x < w / 2
        edge, end = (ox, ox - 3) if left else (ox + w, ox + w + 3)
        items += [f'<path class="dim" d="M{n(ox + x)} {n(oy + y)}H{n(end)}"/>',
                  f'<text x="{n(end + (-0.5 if left else 0.5))}" y="{n(oy + y + 0.6)}" class="{"end" if left else ""}">X {x:.2f}  Y {y:.3f}</text>']
    notes = [f'{L.VARIANT} panel, front view, mm from the top-left corner', f'Outline {w:.2f} x {h:.2f}',
             f'Jack bores 4 x dia {L.JACK_BORE_D}, 2 slots {L.FIX_L} x {L.FIX_D}', 'Review drawing. Physical hold: not for ordering.']
    items += [f'<text x="2" y="{n(oy + h + 5 + 2.6 * i)}">{t}</text>' for i, t in enumerate(notes)]
    pw, ph = w + 2 * ox, h + oy + 16
    out.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(pw * scale)}" height="{n(ph * scale)}" viewBox="0 0 {n(pw)} {n(ph)}">\n'
                   '<style>text{font:1.7px sans-serif;fill:#111}.mid{text-anchor:middle}.end{text-anchor:end}'
                   'rect,circle,path{fill:none;stroke:#111;stroke-width:.15}.dim{stroke:#777;stroke-width:.08}</style>\n'
                   '<rect width="100%" height="100%" style="fill:#fff;stroke:none"/>\n' + '\n'.join(items) + '\n</svg>\n')


def main() -> None:
    board()
    panel()
    drawings, fab = CAD / 'drawings', CAD / 'fab'
    for d in (drawings, fab):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir()
    X.assembly_drawing(BOARD, drawings / f'{L.VARIANT}-assembly.svg', f'{L.VARIANT} rev {L.REVISION}: white, pink, blue and brown noise')
    X.layer_svg(BOARD, drawings / f'{L.VARIANT}-rear-copper.svg', 'B.Cu,B.Mask,B.Silkscreen,Edge.Cuts', mirror=True)
    X.layer_svg(BOARD, drawings / f'{L.VARIANT}-front-copper.svg', 'F.Cu,F.Mask,Edge.Cuts')
    panel_drawing(drawings / f'{L.VARIANT}-panel.svg')
    (drawings / 'panel-front.svg').write_text(A.svg(FACE))
    X.gerbers(BOARD, fab / 'gerber')
    X.gerbers(PANEL, fab / 'panel-gerber')
    X.bom(BOARD, fab / f'{L.VARIANT}-bom.csv')
    X.placement(BOARD, fab / f'{L.VARIANT}-placement.csv')
    X.check_placement(BOARD, fab / f'{L.VARIANT}-bom.csv', fab / f'{L.VARIANT}-placement.csv')
    G.write_glb(BOARD, A.meshes(FACE, L.BOARD_T + G.FRONT_Z), CAD / f'assembly/{L.VARIANT}-assembly.glb', X.parts(BOARD), L.BOARD_T, L.PANEL_T,
                nuts=A.nut_colours(FACE))


if __name__ == '__main__':
    main()
