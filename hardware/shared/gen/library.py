#!/usr/bin/env python3
"""Project symbol, footprint and 3D model library.

    python3 library.py --ao PATH --osc PATH --central PATH           # rebuild from checkouts of the source repositories
    python3 library.py --check                        # offline: committed files match the receipt and the generated files
    python3 library.py --check --ao PATH --osc PATH --central PATH   # also rebuild from the checkouts and compare

Most symbols, footprints and package models are copies from tzdm-ao and tzdm-osc with only the library name changed: pads
and drills are untouched. The jack comes from
tzdm-central. The symbols of the fuse, the regulator and NOISE2 and the footprint of its socket are drawn
here, and the jack model comes from model_geometry.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec  # noqa: E402
from core import block  # noqa: E402

LIBDIR = HERE.parent / 'lib'
SOURCES = {'ao': ('https://github.com/Takazudo/tzdm-ao', 'ba6106f16a77505a587bb8daa672a2745f8407d5'),
           'osc': ('https://github.com/Takazudo/tzdm-osc', '3aed1b98d102378028766a1818359b335164da22'),
           'central': ('https://github.com/Takazudo/tzdm-central', '70f7b1be24107650977f50a60f91b6d41b603843')}
LIB = {repo: f'hardware/shared/lib/tzdm-{repo}' for repo in SOURCES}
SYM = f'{spec.LIB}.kicad_sym'
WRL = f'{spec.LIB}.3dshapes/{spec.JACK_FP}.wrl'
RECEIPT = 'library-receipts.json'
JACK_SYMBOL, JACK_MASTER = 'catalog/symbols/PJ301CM.kicad_sym', f'catalog/footprints/{spec.JACK_FP}.kicad_mod'      # in tzdm-central
SYMBOLS = ('OPA4197IPWR', 'D_Schottky', 'Conn_02x05_Odd_Even', 'R', 'C', 'PWR_FLAG')
SOCKET = f'{spec.LIB}.pretty/{spec.SOCKET_FP}.kicad_mod'
FOOTPRINTS = sorted({p.footprint.split(':')[1] for s in spec.SHEETS for p in s.parts if p.footprint} - {spec.SOCKET_FP})
WRLS = {'IC_TSSOP-14_4.4x5.0': 'ao', 'IC_SOIC-8_3.9x4.9': 'osc', spec.SHROUDED_FP: 'osc'}
# KiCad 10.0.9 package models as merged meshes for the 3D views; the jack, the headers and the socket are drawn by model_geometry.py.
MESHES = [f for f in FOOTPRINTS if f not in spec.THROUGH_HOLE]
FROM_OSC = ('SOIC-8_3.9x4.9mm_P1.27mm', spec.SHROUDED_FP)
MESH_LICENCE = 'KiCad libraries licence: https://www.kicad.org/libraries/license/'

_FONT = '(effects (font (size 1.27 1.27)){})'
POLYFUSE = f"""(symbol "Polyfuse"
    (pin_numbers (hide yes))
    (pin_names (offset 0) (hide yes))
    (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "F" (at 2.54 1.27 0) {_FONT.format(' (justify left)')})
    (property "Value" "Polyfuse" (at 2.54 -1.27 0) {_FONT.format(' (justify left)')})
    (property "Footprint" "" (at 0 0 0) {_FONT.format(' (hide yes)')})
    (property "Datasheet" "" (at 0 0 0) {_FONT.format(' (hide yes)')})
    (property "Description" "Resettable fuse, polymeric positive temperature coefficient" (at 0 0 0) {_FONT.format(' (hide yes)')})
    (symbol "Polyfuse_0_1"
      (rectangle (start -0.762 2.54) (end 0.762 -2.54) (stroke (width 0.254) (type default)) (fill (type none)))
      (polyline (pts (xy 0 2.54) (xy 0 -2.54)) (stroke (width 0) (type default)) (fill (type none)))
      (polyline (pts (xy -1.524 2.54) (xy -1.524 1.524) (xy 1.524 -1.524) (xy 1.524 -2.54)) (stroke (width 0) (type default)) (fill (type none)))
    )
    (symbol "Polyfuse_1_1"
      (pin passive line (at 0 3.81 270) (length 1.27) (name "" {_FONT.format('')}) (number "1" {_FONT.format('')}))
      (pin passive line (at 0 -3.81 90) (length 1.27) (name "" {_FONT.format('')}) (number "2" {_FONT.format('')}))
    )
  )"""



def _symbol(name: str, description: str, half: tuple[float, float], pins: list[tuple]) -> str:
    """A box with pins: (number, name, electrical type, x, y, angle)."""
    hide = _FONT.format(' (hide yes)')
    body = '\n      '.join(f'(pin {kind} line (at {x:g} {y:g} {angle}) (length 2.54) (name "{label}" {_FONT.format("")}) (number "{n}" {_FONT.format("")}))'
                           for n, label, kind, x, y, angle in pins)
    return f"""(symbol "{name}"
    (pin_names (offset 1.016))
    (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 2.54 0) {_FONT.format('')})
    (property "Value" "{name}" (at 0 -2.54 0) {_FONT.format('')})
    (property "Footprint" "" (at 0 0 0) {hide})
    (property "Datasheet" "" (at 0 0 0) {hide})
    (property "Description" "{description}" (at 0 0 0) {hide})
    (symbol "{name}_0_1"
      (rectangle (start {-half[0]:g} {half[1]:g}) (end {half[0]:g} {-half[1]:g}) (stroke (width 0.254) (type default)) (fill (type background)))
    )
    (symbol "{name}_1_1"
      {body}
    )
  )"""


# TI SLVS010X, D package: 1 output, 2, 3, 6 and 7 common, 8 input, 4 and 5 not connected.
REGULATOR = _symbol('UA78L05ACDR', '+5 V 100 mA linear regulator, SOIC-8', (10.16, 5.08), [
    ('8', 'IN', 'power_in', -12.7, 2.54, 0), ('1', 'OUT', 'power_out', 12.7, 2.54, 180),
    *((n, 'COM', 'power_in', x, -7.62, 90) for n, x in zip('2367', (-6.35, -3.81, -1.27, 1.27))),
    ('4', 'NC', 'no_connect', 12.7, 0, 180), ('5', 'NC', 'no_connect', 12.7, -2.54, 180)])
# Electric Druid NOISE2 data sheet, page 2. Pins 2, 4, 5 and 6 are unused digital inputs.
NOISE2 = _symbol('NOISE2', 'White and pink noise generator, DIP-8', (7.62, 7.62), [
    ('1', '+5V', 'power_in', 0, 10.16, 270), ('8', '0V', 'power_in', 0, -10.16, 90),
    *((n, 'unused', 'input', -10.16, y, 0) for n, y in zip('2456', (5.08, 2.54, 0, -2.54))),
    ('3', 'WHITE', 'output', 10.16, 2.54, 180), ('7', 'PINK', 'output', 10.16, -2.54, 180)])


def socket_footprint() -> bytes:
    """DIP-8, rows along y as in KiCad's DIP footprints. Holes and body from CONNFLY drawing C-DS1001-01-XXXXX-E, 08 positions."""
    x0, y0, x1, y1 = 3.81 - 5.08, 3.81 - 5.08, 3.81 + 5.08, 3.81 + 5.08
    by = 0.5 + 0.25         # length tolerance, both ends, plus the courtyard margin
    line = lambda layer, width, *points: [f'  (fp_line (start {ax:.3f} {ay:.3f}) (end {bx:.3f} {by_:.3f}) (stroke (width {width}) (type solid)) (layer "{layer}"))'
                                          for (ax, ay), (bx, by_) in zip(points, points[1:])]
    box = lambda d: [(x0 - d, y0 - d), (x1 + d, y0 - d), (x1 + d, y1 + d), (x0 - d, y1 + d), (x0 - d, y0 - d)]
    text = lambda key, value, y, layer: f'  (property "{key}" "{value}" (at 3.810 {y:.3f} 0) (layer "{layer}") (effects (font (size 1 1) (thickness 0.15))))'
    pads = {str(n + 1): (0, 2.54 * n) for n in range(4)} | {str(8 - n): (7.62, 2.54 * n) for n in range(4)}
    out = [f'(footprint "{spec.SOCKET_FP}"', '  (version 20260206)', '  (generator "tzdm_noise_library")', '  (generator_version "10.0")', '  (layer "F.Cu")',
           '  (descr "CONNFLY DS1001-01-08 machined-pin DIP-8 socket, 7.62 between rows, 0.80 holes")', text('Reference', 'REF**', y0 - 2, 'F.SilkS'),
           text('Value', spec.SOCKET_FP, y1 + 2, 'F.Fab'), '  (attr through_hole)', *line('F.Fab', 0.1, *box(0)), *line('F.CrtYd', 0.05, *box(by)),
           # The notch marks the pin 1 end and stays readable with the chip fitted.
           *line('F.SilkS', 0.15, (2.81, y0 - 0.12), (x0 - 0.12, y0 - 0.12), (x0 - 0.12, y1 + 0.12), (x1 + 0.12, y1 + 0.12), (x1 + 0.12, y0 - 0.12), (4.81, y0 - 0.12),
                 (4.81, y0 + 0.9), (2.81, y0 + 0.9), (2.81, y0 - 0.12)),
           f'  (fp_circle (center {x0 - 0.75:.3f} 0.000) (end {x0 - 0.5:.3f} 0.000) (stroke (width 0.2) (type solid)) (fill solid) (layer "F.SilkS"))']
    out += [f'  (pad "{n}" thru_hole {"rect" if n == "1" else "circle"} (at {x:g} {y:g}) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask"))' for n, (x, y) in pads.items()]
    return ('\n'.join([*out, '  (embedded_fonts no)', ')']) + '\n').encode()

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def wrl() -> bytes:
    import model_geometry
    return model_geometry.wrl().encode()


def build(paths: dict[str, Path]) -> dict[str, bytes]:
    def show(repo, path):
        return subprocess.run(['git', '-C', str(paths[repo]), 'show', f'{SOURCES[repo][1]}:{path}'], check=True, capture_output=True).stdout
    at = lambda name: 'osc' if name in FROM_OSC else 'ao'
    # file here: (repository, path there)
    sources = {SYM: ('ao', f'{LIB["ao"]}.kicad_sym')}
    sources |= {f'{spec.LIB}.pretty/{f}.kicad_mod': (at(f), f'{LIB[at(f)]}.pretty/{f}.kicad_mod') for f in FOOTPRINTS}
    sources[f'{spec.LIB}.pretty/{spec.JACK_FP}.kicad_mod'] = ('central', JACK_MASTER)
    sources |= {f'{spec.LIB}.3dshapes/{f}.wrl': (r, f'{LIB[r]}.3dshapes/{f}.wrl') for f, r in WRLS.items()}
    meshes = {'ao': 'hardware/shared/models/kicad-packages', 'osc': 'hardware/shared/lib/packages'}
    sources |= {f'packages/{f}.glb': (at(f), f'{meshes[at(f)]}/{f}.glb') for f in MESHES}
    raw = {k: show(*v) for k, v in sources.items()}
    out = {k: v.replace(f'tzdm-{sources[k][0]}'.encode(), spec.LIB.encode()) if k.endswith('.kicad_mod') else v for k, v in raw.items()}
    text = raw[SYM].decode()
    symbols = [block(text, f'(symbol "{name}"').replace('tzdm-ao', spec.LIB) for name in SYMBOLS]
    jack = show('central', JACK_SYMBOL)
    symbols += [block(jack.decode(), '(symbol "PJ301CM"').replace('tzdm-central', spec.LIB), POLYFUSE, REGULATOR, NOISE2]
    out[SYM] = ('(kicad_symbol_lib\n  (version 20241209)\n  (generator "tzdm_noise_library")\n  (generator_version "10.0")\n  '
                + '\n  '.join(symbols) + '\n)\n').encode()
    out |= {WRL: wrl(), SOCKET: socket_footprint()}
    manifest = json.loads(show('ao', f'{meshes["ao"]}/manifest.json'))['packages']
    osc_receipt = json.loads(show('osc', 'hardware/shared/lib/library-receipts.json'))['files']
    receipt = {'sources': {k: {'repository': url, 'commit': commit} for k, (url, commit) in SOURCES.items()}, 'files': {}}
    for k, v in out.items():
        entry = {'sha256': sha(v)}
        if k in sources:
            entry |= {'repository': sources[k][0], 'from': sources[k][1], 'source_sha256': sha(raw[k])}
            entry['change'] = 'selected symbols, library name; fuse, regulator and NOISE2 symbols drawn by library.py' if k == SYM else 'library name only' if v != raw[k] else 'none'
        else:
            entry['generated_by'] = f'hardware/shared/gen/{"library" if k == SOCKET else "model_geometry"}.py'
        if k.startswith('packages/') and sources[k][0] == 'osc':
            entry |= {f: osc_receipt[k][f] for f in ('fidelity', 'licence', 'step', 'step_sha256')}
        elif k.startswith('packages/'):
            m = manifest[Path(k).stem]
            entry |= {'fidelity': f'family: {m["note"]}; display only, not proven for the fitted part', 'licence': MESH_LICENCE,
                      'step': f'kicad-packages3D 10.0.9 {m["step"]}', 'step_sha256': m['step_sha256']}
        if k == SYM:
            entry['jack_symbol'] = {'repository': 'central', 'from': JACK_SYMBOL, 'source_sha256': sha(jack)}
        receipt['files'][k] = entry
    return out | {RECEIPT: (json.dumps(receipt, indent=2) + '\n').encode()}


def check() -> list[str]:
    receipt = json.loads((LIBDIR / RECEIPT).read_text())
    problems = [f'{k}: differs from the receipt' for k, v in receipt['files'].items() if sha((LIBDIR / k).read_bytes()) != v['sha256']]
    present = {str(p.relative_to(LIBDIR)) for p in LIBDIR.rglob('*') if p.is_file()}
    problems += [f'{k}: not in the receipt' for k in sorted(present - set(receipt['files']) - {RECEIPT})]
    if (LIBDIR / WRL).read_bytes() != wrl():
        problems.append(f'{WRL}: differs from model_geometry.py')
    if (LIBDIR / SOCKET).read_bytes() != socket_footprint():
        problems.append(f'{SOCKET}: differs from library.py')
    library = (LIBDIR / SYM).read_text()
    problems += [f'{SYM}: a symbol differs from library.py' for symbol in (POLYFUSE, REGULATOR, NOISE2) if symbol not in library]
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--ao', type=Path)
    ap.add_argument('--osc', type=Path)
    ap.add_argument('--central', type=Path)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    paths = {'ao': a.ao, 'osc': a.osc, 'central': a.central}
    if not a.check and not all(paths.values()):
        ap.error('--ao PATH, --osc PATH and --central PATH are required to rebuild')
    files = build(paths) if all(paths.values()) else {}
    if a.check:
        problems = check() + [f'{k}: differs from a rebuild' for k, v in files.items() if (LIBDIR / k).read_bytes() != v]
        for p in problems:
            print('FAIL', p)
        if not problems:
            print('PASS library matches its receipt' + (' and a rebuild from its sources' if files else ''))
        return 1 if problems else 0
    for k, v in files.items():
        (LIBDIR / k).parent.mkdir(parents=True, exist_ok=True)
        (LIBDIR / k).write_bytes(v)
    print(f'{len(files)} files written')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
