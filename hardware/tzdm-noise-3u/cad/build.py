#!/usr/bin/env python3
"""Write every generated 3U file from layout.py (KiCad's python + trimesh).

    /usr/bin/python3 hardware/tzdm-noise-3u/cad/build.py [--renders DIR]

--renders also writes KiCad pictures to DIR. They are for looking at and are not committed.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
CAD = Path(__file__).resolve().parent
sys.path[:0] = [str(CAD), str(CAD.parents[1] / 'shared/gen')]
import pcbnew  # noqa: E402

import board_tools as T  # noqa: E402
import exports as X  # noqa: E402
import layout as L  # noqa: E402
import model_geometry as G  # noqa: E402

PCB, PANEL = CAD / f'{L.VARIANT}.kicad_pcb', CAD / f'{L.VARIANT}-panel.kicad_pcb'
LAYERS = {L.F: pcbnew.F_Cu, L.B: pcbnew.B_Cu}


def draw_board():
    board = T.new_board(L.BOARD_T, L.VARIANT, L.REVISION)
    T.place_parts(board, L.VARIANT, L.positions())
    (x0, x1), (y0, y1) = L.BOARD_X, L.BOARD_Y
    T.outline(board, x0, y0, x1, y1)
    tracks, vias = L.copper()
    for net, layer, width, points in tracks:
        T.track(board, net, points, LAYERS[layer], width)
    for net, x, y in vias:
        T.via(board, net, x, y)
    T.gnd_pour(board, x0 + L.POUR_INSET, y0 + L.POUR_INSET, x1 - L.POUR_INSET, y1 - L.POUR_INSET)
    silk(board)
    return board


def silk(board):
    """Rear marks. Test points are existing pads: the label stands beside the pad with that net."""
    for ref, (_, y, _) in L.JACKS.items():
        T.text(board, f'{ref} {T.spec.JACKS[ref]}', 3.3, y - 2.0, angle=90)
    T.text(board, f'{L.VARIANT} {L.REVISION}', 11.8, 37.0, size=1.2, thickness=0.18, angle=90)
    T.text(board, 'UP', 11.8, 12.8, size=1.2, thickness=0.18)
    for wing in (-0.7, 0.7):
        T.line(board, pcbnew.B_SilkS, (11.8, 10.4), (11.8 + wing, 11.4))
    T.text(board, 'NOISE2', 13.95, 82.0, angle=90)
    T.text(board, '+5V', 11.75, 90.2, angle=90)
    T.text(board, 'VCC', 11.0, 92.6)
    T.text(board, 'VEE', 12.9, 106.0)
    T.text(board, 'GND', 10.8, 54.3)
    # The pin 1 dot of this footprint falls outside the card, so the mark stands under the shroud, for the assembler.
    T.text(board, '1', L.HEADER_X - 3.0, L.HEADER_Y + 5.08)
    T.text(board, '+12 V', 10.31, 101.2, angle=270)
    T.line(board, pcbnew.B_SilkS, (9.85, 104.25), (10.75, 104.25))  # keeps RED STRIPE apart from +12 V
    T.text(board, '-12 V RED STRIPE', 10.31, 111.8, angle=270)


def draw_panel():
    panel = T.new_board(L.PANEL_T, f'{L.VARIANT} panel', L.REVISION)
    T.outline(panel, 0, 0, L.PANEL_W, L.PANEL_H)
    for ref, (x, y, _) in L.JACKS.items():
        T.npth(panel, f'B{ref[1:]}', x, y, L.JACK_BORE_D, ref)
    for ref, (x, y) in L.FIX.items():
        T.npth(panel, ref, x, y, L.FIX_D, 'M3')
    return panel


def write(board, path: Path = PCB) -> None:
    T.save(board, path, T.INTERLOCKED_JACKS)


def widen(svg: Path, width: int = 96) -> None:
    """Room for the notes: the shared drawing is as wide as the two views, which are narrow here."""
    head, body = svg.read_text().split('\n', 1)
    _, _, _, height = re.search(r'viewBox="([^"]*)"', head)[1].split()
    svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width * 8}" height="{float(height) * 8:g}" viewBox="0 0 {width} {height}">\n{body}')


def build() -> None:
    write(draw_board())
    T.panel_project(PANEL.with_suffix('.kicad_pro'))
    T.save(draw_panel(), PANEL, None)


def export() -> None:
    drawings, fab = CAD / 'drawings', CAD / 'fab'
    drawings.mkdir(exist_ok=True)
    fab.mkdir(exist_ok=True)
    X.gerbers(PCB, fab / 'gerber')
    X.gerbers(PANEL, fab / 'panel-gerber')
    X.bom(PCB, fab / f'{L.VARIANT}-bom.csv')
    X.placement(PCB, fab / f'{L.VARIANT}-placement.csv')
    assembly = drawings / f'{L.VARIANT}-assembly.svg'
    X.assembly_drawing(PCB, assembly, L.VARIANT)
    widen(assembly)
    X.layer_svg(PCB, drawings / 'board-front-copper.svg', 'F.Cu,Edge.Cuts')
    X.layer_svg(PCB, drawings / 'board-rear-copper.svg', 'B.Cu,Edge.Cuts', mirror=True)
    X.layer_svg(PANEL, drawings / 'panel-front.svg', 'F.Cu,F.Mask,Edge.Cuts')
    G.write_glb(PCB, PANEL, CAD / f'assembly/{L.VARIANT}-assembly.glb', X.parts(PCB), L.BOARD_T, L.PANEL_T)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--renders', type=Path)
    a = ap.parse_args()
    build()
    export()
    if a.renders:
        a.renders.mkdir(parents=True, exist_ok=True)
        for pcb, name in ((PCB, 'board'), (PANEL, 'panel')):
            for side, view in (('top', 'front'), ('bottom', 'rear')):
                X.render(pcb, a.renders / f'{name}-{view}.png', side, 600, 1800)


if __name__ == '__main__':
    main()
