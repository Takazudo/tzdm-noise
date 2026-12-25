#!/usr/bin/env python3
"""KiCad checks of the committed 1U board: DRC with parity, nets, reproducible files (KiCad's python + trimesh).

    /usr/bin/python3 hardware/tzdm-noise-1u/test/check_board.py
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import pcbnew

sys.dont_write_bytecode = True
VARIANT = Path(__file__).resolve().parents[1]
ROOT = VARIANT.parents[1]
sys.path[:0] = [str(VARIANT / 'cad'), str(ROOT / 'hardware/shared/gen')]
import board_tools as T  # noqa: E402
import exports as X  # noqa: E402
import layout as L  # noqa: E402
import verify  # noqa: E402

SOURCES = {'layout.py', 'panel.py', 'tracks.py', 'build.py', 'width_study.py', 'fp-lib-table', 'sym-lib-table'}

MIN_POUR = {'F.Cu': 600, 'B.Cu': 300}  # mm2 of 864; the front is the ground plane, so few tracks may cut it


def fail(*lines):
    raise SystemExit('FAIL ' + '\n  '.join(lines))


def outputs(root: Path) -> dict[str, bytes]:
    cad = root / 'hardware' / L.VARIANT / 'cad'
    files = [p for p in cad.rglob('*')
             if p.is_file() and p.name not in SOURCES and p.suffix not in ('.kicad_prl', '.lck')]
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in files}


def rebuild(work: Path, edit=None, only_board=False) -> Path:
    """Fresh build in a copy of the hardware folder, with every generated file removed first."""
    shutil.copytree(ROOT / 'hardware', work / 'hardware')
    cad = work / 'hardware' / L.VARIANT / 'cad'
    for name in ('drawings', 'fab', 'assembly'):
        shutil.rmtree(cad / name, ignore_errors=True)
    for f in [*cad.glob('*.kicad_pcb'), *cad.glob('*.kicad_dru'), *cad.glob('*-panel.kicad_pro')]:
        f.unlink()
    if edit:
        name, old, new = edit
        source = (cad / name).read_text()
        if source.count(old) != 1:
            fail(f'mutation target not found once: {old}')
        (cad / name).write_text(source.replace(old, new))
    command = ['-c', 'import sys; sys.path.insert(0, sys.argv[1]); import build; build.board()', str(cad)] if only_board else [str(cad / 'build.py')]
    subprocess.run([sys.executable, '-B', *command], check=True)
    return cad / f'{L.VARIANT}.kicad_pcb'


def findings(pcb: Path) -> list[str]:
    return T.drc(pcb) + verify.check_nets(L.VARIANT, T.pad_nets(pcb))


# label: (file, text, replacement, text that a finding must contain)
FAULTS = {
    'an open feedback track': ('tracks.py', '(16.15, 17.95), (14.5, 17.95), (14.325, 18.125), (13.95, 18.125)', '(16.15, 17.95), (15.6, 17.95)', 'unconnected_items'),
    'the white track moved onto a ground pin of NOISE2': ('tracks.py', '(28.835, 13.39), (31.21, 13.39)', '(28.835, 13.39), (31.21, 11.0)', 'shorting_items'),
    'a reversed +12 V diode': ('layout.py', "'D1': (15.30, 10.90, 180.0)", "'D1': (15.30, 10.90, 0.0)", 'shorting_items'),
    'NOISE2 turned by half a turn': ('layout.py', '(SOCKET_CX - 3.81, SOCKET_CY + 3.81, 0.0)', '(SOCKET_CX + 3.81, SOCKET_CY - 3.81, 180.0)', 'shorting_items'),
    'two overlapping rear parts': ('layout.py', "'C16': (22.76, 15.95", "'C16': (22.76, 15.40", 'courtyards_overlap'),
    'a ground pour that misses most of the board': ('layout.py', 'POUR_INSET = 0.5', 'POUR_INSET = 9.0', '[GND]'),
    'a board 0.8 narrower on the right': ('layout.py', 'BOARD_X + BOARD_W, ', 'BOARD_X + BOARD_W - 0.8, ', 'copper_edge_clearance'),
}


def main() -> int:
    pcb = VARIANT / f'cad/{L.VARIANT}.kicad_pcb'
    found = findings(pcb) + T.drc(pcb.with_name(f'{L.VARIANT}-panel.kicad_pcb'), parity=False)
    if found:
        fail('board or panel', *found)
    print('PASS DRC: 0 violations, 0 unconnected, 0 parity on the board; 0 violations on the panel; nets match')
    board = pcbnew.LoadBoard(str(pcb))
    filled = {board.GetLayerName(z.GetFirstLayer()): round(z.GetFilledArea() / 1e12) for z in board.Zones()}
    if set(filled) != set(MIN_POUR) or any(filled[k] < v for k, v in MIN_POUR.items()):
        fail(f'ground pour area {filled} mm2, expected at least {MIN_POUR}')
    print(f'PASS ground pour: {filled} mm2')
    placed = {r: (round(j['x'] - T.ORIGIN[0], 4), round(j['y'] - T.ORIGIN[1], 4), j['rot'] % 360) for r, j in X.parts(pcb).items()}
    want = {r: (round(x, 4), round(y, 4), rot % 360) for r, (x, y, rot) in L.PARTS.items()}
    if placed != want:
        fail(f'parts at {placed}, layout.py gives {want}')
    with tempfile.TemporaryDirectory() as d:
        # Each job is its own process, so threads are enough to run them side by side.
        with ThreadPoolExecutor(4) as pool:
            same = pool.submit(rebuild, Path(d) / 'same')
            faults = {label: pool.submit(lambda i=i, edit=edit: T.drc(rebuild(Path(d) / str(i), edit, only_board=True)))
                      for i, (label, (*edit, _)) in enumerate(FAULTS.items())}
        same.result()
        have, fresh = outputs(ROOT), outputs(Path(d) / 'same')
        differ = sorted(n for n in have.keys() | fresh.keys() if have.get(n) != fresh.get(n))
        if differ:
            fail('committed files differ from a fresh build:', *differ)
        print(f'PASS rebuild: {len(fresh)} files identical, including the assembly model, parts list and placement file')
        for label, (*_, text) in FAULTS.items():
            if not any(text in f for f in faults[label].result()):
                fail(f'accepts {label}')
            print(f'PASS rejects {label}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
