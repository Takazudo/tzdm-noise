#!/usr/bin/env python3
"""Where the ground current of NOISE2 flows, and what it does to the op amp's ground (KiCad's python + numpy).

    /usr/bin/python3 hardware/tzdm-noise-1u/test/check_ground.py

Solves both filled ground pours of the committed board as resistive sheets on a 0.1 mm grid: 10 mA, the whole supply
budget of the chip, enters at U1 pin 8 and leaves at the six ground pins of the header. DC only, 1 oz copper; vias and
plated holes count as 1 milliohm.
"""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pcbnew

sys.dont_write_bytecode = True
VARIANT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(VARIANT / 'cad'), str(VARIANT.parent / 'shared/gen')]
import board_tools as T  # noqa: E402
import layout as L  # noqa: E402

H = 0.1                       # grid, mm
SHEET, HOLE = 0.5e-3, 1e-3    # ohm per square of 1 oz copper, ohm per via
CURRENT = 0.010
OPAMP = [('R3', '2'), ('R5', '2'), ('R6', '2'), ('R8', '2'), ('U2', '10'), ('U2', '12')]  # signal ground points
LIMIT = 10.0                  # microvolts between any two of them; the quietest output is 1.35 V RMS, so -103 dB
NX, NY = round(L.BOARD_W / H), round(L.BOARD_H / H)


def cell(point) -> tuple[int, int]:
    return int((point.x / 1e6 - T.ORIGIN[0] - L.BOARD_X) / H), int((point.y / 1e6 - T.ORIGIN[1] - L.BOARD_Y) / H)


def fill(polygons) -> np.ndarray:
    """Even-odd raster of the outlines and holes of a polygon set, sampled at the cell centres."""
    out = np.zeros((NY, NX), bool)
    rings = [polygons.Outline(i) for i in range(polygons.OutlineCount())]
    rings += [polygons.Hole(i, j) for i in range(polygons.OutlineCount()) for j in range(polygons.HoleCount(i))]
    cx = (np.arange(NX) + 0.5) * H
    for ring in rings:
        p = np.array([(ring.CPoint(i).x / 1e6 - T.ORIGIN[0] - L.BOARD_X, ring.CPoint(i).y / 1e6 - T.ORIGIN[1] - L.BOARD_Y)
                      for i in range(ring.PointCount())])
        for (ax, ay), (bx, by) in zip(p, np.roll(p, -1, 0)):
            for row in range(max(0, int(min(ay, by) / H - 0.5)), min(NY, int(max(ay, by) / H + 1.5))):
                y = (row + 0.5) * H
                if (ay > y) != (by > y):
                    out[row] ^= cx > ax + (y - ay) * (bx - ax) / (by - ay)
    return out


def model(board):
    copper, pads, holes = np.zeros((2, NY, NX), bool), {}, []
    for zone in board.Zones():
        copper[int(zone.GetFirstLayer() == pcbnew.B_Cu)] |= fill(zone.GetFilledPolysList(zone.GetFirstLayer()))
    ground = [p for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() == T.spec.GND]
    ground += [t for t in board.GetTracks() if t.GetNetname() == T.spec.GND]
    for item in ground:
        for layer, side in ((pcbnew.F_Cu, 0), (pcbnew.B_Cu, 1)):
            if item.IsOnLayer(layer):
                shape = pcbnew.SHAPE_POLY_SET()
                item.TransformShapeToPolygon(shape, layer, 0, pcbnew.FromMM(0.01), pcbnew.ERROR_INSIDE)
                copper[side] |= fill(shape)
        if item.GetClass() == 'PAD':
            pads[item.GetParentFootprint().GetReference(), item.GetNumber()] = cell(item.GetPosition())
        if item.HasHole():
            holes.append(cell(item.GetPosition()))
    return copper, pads, holes


def solve(copper, pads, holes) -> np.ndarray:
    """Potential of every cell, by conjugate gradients."""
    across, down = copper[:, :, 1:] & copper[:, :, :-1], copper[:, 1:] & copper[:, :-1]
    hx, hy = np.array(holes).T
    sinks = [pads['P1', n] for n in '345678']

    def current(v):
        out = np.zeros_like(v)
        step = (v[:, :, 1:] - v[:, :, :-1]) * across / SHEET
        out[:, :, 1:] += step
        out[:, :, :-1] -= step
        step = (v[:, 1:] - v[:, :-1]) * down / SHEET
        out[:, 1:] += step
        out[:, :-1] -= step
        step = (v[0, hy, hx] - v[1, hy, hx]) / HOLE
        np.add.at(out[0], (hy, hx), step)
        np.add.at(out[1], (hy, hx), -step)
        for x, y in sinks:
            out[:, y, x] += v[:, y, x] * 1e5
        return out
    residual = np.zeros((2, NY, NX))
    x, y = pads['U1', '8']
    residual[:, y, x] = CURRENT / 2
    v, step = np.zeros_like(residual), residual.copy()
    power = (residual ** 2).sum()
    for _ in range(20000):
        flow = current(step)
        size = power / (step * flow).sum()
        v += size * step
        residual -= size * flow
        if np.abs(residual).max() < 1e-8:
            return v
        power, last = (residual ** 2).sum(), power
        step = residual + power / last * step
    raise SystemExit('FAIL ground model did not converge')


def measure(copper, pads, holes):
    v = solve(copper, pads, holes)
    at = {pin: v[1, pads[pin][1], pads[pin][0]] * 1e6 for pin in [*OPAMP, ('U1', '8')]}
    points = [at[p] for p in OPAMP]
    return v, at['U1', '8'], min(points), max(points)


def main() -> int:
    copper, pads, holes = model(pcbnew.LoadBoard(str(VARIANT / f'cad/{L.VARIANT}.kicad_pcb')))
    v, chip, low, high = measure(copper, pads, holes)
    # Share of the current in each third of the board height, through a cut between the op amp and the header.
    cut = round((L.PARTS['U2'][0] - L.BOARD_X) / H)
    flow = (v[:, :, cut] - v[:, :, cut - 1]) * (copper[:, :, cut] & copper[:, :, cut - 1]) / SHEET
    thirds = [flow[:, NY * i // 3:NY * (i + 1) // 3].sum() / flow.sum() for i in range(3)]
    if high - low >= LIMIT or abs(flow.sum() / CURRENT - 1) > 0.01:
        print(f'FAIL ground: op amp ground points {high - low:.1f} uV apart, limit {LIMIT:g}; {flow.sum() * 1e3:.2f} mA of {CURRENT * 1e3:g} through the cut')
        return 1
    print(f'PASS ground: {CURRENT * 1e3:g} mA from NOISE2 lift U1 pin 8 by {chip:.1f} uV and the op amp ground points by '
          f'{low:.1f} to {high:.1f} uV: {high - low:.1f} uV apart, limit {LIMIT:g}')
    print(f'  through a cut at U2: front {flow[0].sum() / flow.sum():.0%}, rear {flow[1].sum() / flow.sum():.0%}; '
          f'top, middle and bottom third {", ".join(f"{t:.0%}" for t in thirds)}')
    slotted = copper.copy()
    slotted[0, :, cut - 5:cut + 5] = False
    _, _, low, high = measure(slotted, pads, holes)
    if high - low < LIMIT:
        print(f'FAIL accepts a front ground plane cut through under U2 ({high - low:.1f} uV)')
        return 1
    print(f'PASS rejects a front ground plane cut through under U2 ({high - low:.1f} uV)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
