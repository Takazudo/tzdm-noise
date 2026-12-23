#!/usr/bin/env python3
"""Schematic gate for both variants, from KiCad's own ERC and netlist exports.

    python3 verify.py [--mutate]

check_nets() traces the circuit from the jacks and the header with the data sheet pin numbers below, without reading
the specification: it also runs on a board's pad nets. The netlist is then compared with the specification, and every
part with the component inventory. --mutate breaks a copy once per rule and requires the matching finding.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec  # noqa: E402

REPO = HERE.parents[2]
KICAD = '10.0.9'
INVENTORY = REPO / '.claude/skills/component-spec-audit/references/inventory.json'

# Data sheet pins. OPA4197 PW package (TI SBOS737): out, in-, in+ per section; V+ 4, V- 11.
OPA = {'A': ('1', '2', '3'), 'B': ('7', '6', '5'), 'C': ('8', '9', '10'), 'D': ('14', '13', '12')}
OPA_VP, OPA_VM = '4', '11'
CATHODE, ANODE = '1', '2'                           # D_SMA footprint: pad 1 is the cathode band
HEADER = {'-12': ('1', '2'), 'gnd': ('3', '4', '5', '6', '7', '8'), '+12': ('9', '10')}  # Doepfer A-100 10-pin bus
NOISE = {'+5': '1', 'white': '3', 'pink': '7', '0': '8', 'unused': ('2', '4', '5', '6')}     # Electric Druid NOISE2 data sheet, page 2
REG = {'out': '1', 'common': ('2', '3', '6', '7'), 'in': '8', 'nc': ('4', '5')}                # TI SLVS010X, D package
KINDS = {**{line[4]: kind for kind, line in spec.LINES.items()}, spec.LINES['plain'][4]: 'header', spec.LINES['shrouded'][4]: 'header'}
FIELDS = ('MPN', 'Manufacturer', 'LCSC')


def kicad(*args) -> str:
    r = subprocess.run(['kicad-cli', *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'kicad-cli {" ".join(map(str, args))} failed: {r.stdout}{r.stderr}')
    return r.stdout.strip()


def read_netlist(path: Path):
    """({net name: set of (ref, pin)}, {ref: (MPN, manufacturer, LCSC code, footprint)})."""
    root = ET.parse(path).getroot()
    nets = {n.get('name'): {(x.get('ref'), x.get('pin')) for x in n.iter('node')} for n in root.iter('net')}
    parts = {c.get('ref'): (*(c.findtext(f'fields/field[@name="{f}"]') or '' for f in FIELDS), c.findtext('footprint').split(':')[-1])
             for c in root.iter('comp')}
    return nets, parts


class Trace:
    """Follows nets through parts, and collects findings instead of stopping."""

    def __init__(self, nets, kinds):
        self.nets, self.kinds, self.errors = nets, kinds, []
        self.at = {node: name for name, nodes in nets.items() for node in nodes}

    def need(self, ok, message):
        if not ok:
            self.errors.append(message)
        return ok

    def on(self, net, kind):
        """Pins of one kind of part on a net."""
        return sorted(n for n in self.nets.get(net, ()) if self.kinds.get(n[0]) == kind)

    def through(self, net, kind, label):
        """(reference, net on the other side) of the only two-pin part of this kind on a net."""
        found = self.on(net, kind)
        if not self.need(len(found) == 1, f'{label}: expected one {kind} on {net}, found {[r for r, _ in found]}'):
            return None, None
        ref, pin = found[0]
        return ref, self.at.get((ref, '2' if pin == '1' else '1'))

    def between(self, a, b, kind, label):
        """The only two-pin part of this kind on net a, which must end on net b."""
        ref, end = self.through(a, kind, label)
        self.need(ref is None or end == b, f'{label}: the {kind} on {a} ends on {end}, not {b}')
        return ref

    def members(self, net, want, label):
        self.need(self.nets.get(net, set()) == set(want),
                  f'{label}: {net} holds {sorted(self.nets.get(net, set()) ^ set(want), key=str)} more or less than expected')


def check_nets(variant: str, nets: dict[str, set], kinds: dict[str, str] | None = None) -> list[str]:
    """Findings of the circuit rules on {net name: {(ref, pin)}}, from a schematic or from board pads."""
    kinds = kinds or {ref: KINDS[p['MPN']] for ref, p in spec.placed(variant).items()}
    t = Trace(nets, kinds)
    gnd, vcc, vee = spec.GND, spec.VCC, spec.VEE
    header = [r for r, k in kinds.items() if k == 'header']
    t.need(len(header) == 1, f'expected one header, found {header}')
    rail = {name: {t.at.get((header[0], p)) for p in pins} for name, pins in HEADER.items()}
    t.need(rail['gnd'] == {gnd}, f'header ground pins are on {rail["gnd"]}')
    for name, supply, first, second in (('+12', vcc, ANODE, CATHODE), ('-12', vee, CATHODE, ANODE)):
        if not t.need(len(rail[name]) == 1, f'header {name} V pins are on {rail[name]}'):
            continue
        raw = next(iter(rail[name]))
        ref, middle = t.through(raw, 'schottky', f'{name} V entry')
        if ref is None:
            continue
        t.need(t.at.get((ref, first)) == raw and t.at.get((ref, second)) == middle, f'{name} V entry: {ref} is reversed')
        t.members(raw, [(header[0], p) for p in HEADER[name]] + [(ref, first)], f'{name} V entry')
        fuse, end = t.through(middle, 'fuse', f'{name} V entry')
        t.need(end == supply, f'{name} V entry: the fuse feeds {end}, not {supply}')
        t.members(middle, [(ref, second), (fuse, '1')], f'{name} V entry')
        bulk = [r for r, _ in t.on(supply, '10u') if {t.at.get((r, '1')), t.at.get((r, '2'))} == {supply, gnd}]
        t.need(len(bulk) == 1, f'{supply} has bulk capacitors {bulk}')

    only = lambda kind: next(iter(sorted(r for r, k in kinds.items() if k == kind)))
    noise, amp, reg = only('noise'), only('opamp'), only('regulator')
    p5 = spec.P5V

    # +5 V: VCC, 100 ohm, regulator, and nothing but NOISE2 and capacitors behind it.
    feed = t.at.get((reg, REG['in']))
    r_feed, end = t.through(vcc, '100', '+5 V supply')
    t.need(end == feed, f'+5 V supply: the filter feeds {end}, not {reg} pin {REG["in"]}')
    c_feed = t.between(feed, gnd, '1u', '+5 V supply, regulator input')
    t.members(feed, [(reg, REG['in']), (r_feed, '2'), (c_feed, '1')], '+5 V supply, regulator input')
    t.need(t.at.get((reg, REG['out'])) == p5, f'+5 V supply: {reg} pin {REG["out"]} is on {t.at.get((reg, REG["out"]))}')
    for pin in REG['common']:
        t.need(t.at.get((reg, pin)) == gnd, f'+5 V supply: {reg} pin {pin} is on {t.at.get((reg, pin))}')
    c_bulk, c_near = (t.between(p5, gnd, kind, '+5 V supply, output') for kind in ('10u', '100n'))
    t.members(p5, [(reg, REG['out']), (noise, NOISE['+5']), (c_bulk, '1'), (c_near, '1')], '+5 V supply, output')

    # NOISE2
    for pin in (NOISE['0'], *NOISE['unused']):
        t.need(t.at.get((noise, pin)) == gnd, f'NOISE2 pin {pin} is on {t.at.get((noise, pin))}, not {gnd}')
    white, pink = t.at.get((noise, NOISE['white'])), t.at.get((noise, NOISE['pink']))
    r_white = t.through(white, '5.6k', 'NOISE2 white output')[0]
    t.members(white, [(noise, NOISE['white']), (r_white, '1')], 'NOISE2 white output')
    c_pink = t.through(pink, '100n', 'NOISE2 pink output')[0]
    t.members(pink, [(noise, NOISE['pink']), (c_pink, '1')], 'NOISE2 pink output')

    # Amplifiers, each found from its own jack
    t.need(t.at.get((amp, OPA_VP)) == vcc and t.at.get((amp, OPA_VM)) == vee, f'{amp} supply pins are wrong')
    stage, used = {}, {}
    for jack, colour in spec.JACKS.items():
        out = t.at.get((jack, 'T'))
        r_out, drive = t.through(out, '1k', f'{colour} {jack}')
        t.members(out, [(jack, 'T'), (r_out, '2')], f'{colour} {jack} tip: only the 1k may be on it')
        t.need(t.at.get((jack, 'S')) == gnd, f'{jack}: sleeve is on {t.at.get((jack, "S"))}')
        switch = t.at.get((jack, 'TN'))
        t.need(switch is None or (len(nets[switch]) == 1 and switch.startswith('unconnected-')), f'{jack}: switch contact is on {switch}')
        section = [n for n, pins in OPA.items() if t.at.get((amp, pins[0])) == drive]
        if not t.need(len(section) == 1, f'{colour} {jack}: {drive} is not one op amp output of {amp}'):
            continue
        used[section[0]] = jack
        o, i, p = OPA[section[0]]
        stage[colour] = {'drive': drive, 'sense': t.at.get((amp, i)), 'plus': t.at.get((amp, p)),
                         'drive pins': [(amp, o), (r_out, '1')], 'sense pins': [(amp, i)]}
    if not t.need(len(stage) == 4 and len(used) == 4, f'jacks share op amp sections {used}'):
        return [f'{variant}: {e}' for e in t.errors]

    def feedback(colour, *kinds_):
        s = stage[colour]
        for kind in kinds_:
            ref = t.between(s['sense'], s['drive'], kind, f'{colour} feedback, before the 1k')
            pin = next((p for p in '12' if t.at.get((ref, p)) == s['drive']), '1')
            s['drive pins'].append((ref, pin))
            s['sense pins'].append((ref, '2' if pin == '1' else '1'))

    def pins(net, ref):
        return [(ref, p) for p in '12' if t.at.get((ref, p)) == net]

    # WHITE: 5.6k, 1n to ground, 100n, 1M to ground, gain 2
    low = t.at.get((r_white, '2'))
    c_low = t.between(low, gnd, '1n', 'WHITE low-pass')
    c_block, plus = t.through(low, '100n', 'WHITE DC block')
    t.need(plus == stage['WHITE']['plus'], f'WHITE: NOISE2 pin 3 does not feed the amplifier of the WHITE jack but {plus}')
    r_bias = t.between(plus, gnd, '1M', 'WHITE bias')
    t.members(low, [(r_white, '2'), *pins(low, c_low), *pins(low, c_block)], 'WHITE low-pass')
    t.members(plus, [*pins(plus, c_block), *pins(plus, r_bias), *((amp, OPA[n][2]) for n, j in used.items() if j == 'J1')], 'WHITE amplifier input')
    s = stage['WHITE']
    ten = t.on(s['sense'], '10k')
    ends = sorted(str(t.at.get((r, '2' if p == '1' else '1'))) for r, p in ten)
    t.need(ends == sorted([gnd, s['drive']]), f'WHITE feedback, before the 1k: the 10k resistors end on {ends}')
    s['sense pins'] += ten
    s['drive pins'] += t.on(s['drive'], '10k')
    feedback('WHITE', '100p')
    # PINK: 100n, 1M to ground, gain 3.2
    plus = t.at.get((c_pink, '2'))
    t.need(plus == stage['PINK']['plus'], f'PINK: NOISE2 pin 7 does not feed the amplifier of the PINK jack but {plus}')
    r_bias = t.between(plus, gnd, '1M', 'PINK bias')
    t.members(plus, [(c_pink, '2'), *pins(plus, r_bias), *((amp, OPA[n][2]) for n, j in used.items() if j == 'J2')], 'PINK amplifier input')
    feedback('PINK', '33k', '100p')
    r_gain = t.between(stage['PINK']['sense'], gnd, '15k', 'PINK gain')
    stage['PINK']['sense pins'] += pins(stage['PINK']['sense'], r_gain)
    # BLUE from the PINK amplifier and BROWN from the WHITE amplifier, both inverting
    for colour, source, cap, res, around in (('BLUE', 'PINK', '1n', '5.6k', ('33k', '100p')), ('BROWN', 'WHITE', '1u', '47k', ('1M', '10n'))):
        s, origin = stage[colour], stage[source]
        t.need(s['plus'] == gnd, f'{colour}: the non-inverting input is on {s["plus"]}')
        c_in, middle = t.through(origin['drive'], cap, f'{colour} from the {source} amplifier')
        r_in = t.between(middle, s['sense'], res, f'{colour} input')
        t.members(middle, [*pins(middle, c_in), *pins(middle, r_in)], f'{colour} input')
        origin['drive pins'] += pins(origin['drive'], c_in)
        s['sense pins'] += pins(s['sense'], r_in)
        feedback(colour, *around)
    for colour, s in stage.items():
        t.members(s['drive'], s['drive pins'], f'{colour} amplifier output')
        t.members(s['sense'], s['sense pins'], f'{colour} inverting input')
    for supply in (vcc, vee):
        n = sum(1 for r, _ in t.on(supply, '100n') if gnd in (t.at.get((r, '1')), t.at.get((r, '2'))))
        t.need(n == 1, f'{supply} has {n} decoupling capacitors, needs 1')
    t.members(vee, [n for n in nets.get(vee, ()) if kinds.get(n[0]) in ('fuse', '10u', '100n')] + [(amp, OPA_VM)], 'VEE')
    t.members(vcc, [n for n in nets.get(vcc, ()) if kinds.get(n[0]) in ('fuse', '10u', '100n', '100')] + [(amp, OPA_VP)], 'VCC')
    return [f'{variant}: {e}' for e in t.errors]


def inventory(variant: str) -> dict[str, tuple]:
    out = {}
    for line in json.loads(INVENTORY.read_text())['lines']:
        out |= {p['refdes']: (line['mpn'], line['manufacturer'], line['lcsc']) for p in line['placements'] if p['board'] == variant and not p['dnp']}
    return out


def check(root: Path, variant: str, erc=True) -> list[str]:
    sch = root / 'hardware' / variant / 'cad' / f'{variant}.kicad_sch'
    errors = []
    with tempfile.TemporaryDirectory() as d:
        if erc:
            kicad('sch', 'erc', '--severity-all', '--format', 'json', '-o', f'{d}/erc.json', sch)
            report = json.loads(Path(f'{d}/erc.json').read_text())
            errors += [f'{variant}: ERC {v["type"]}: {v["description"]}' for s in report['sheets'] for v in s['violations']]
        kicad('sch', 'export', 'netlist', '--format', 'kicadxml', '-o', f'{d}/net.xml', sch)
        nets, parts = read_netlist(Path(f'{d}/net.xml'))
    unknown = {r: p[0] for r, p in parts.items() if p[0] not in KINDS}
    if unknown:
        return errors + [f'{variant}: unknown parts {unknown}']
    errors += check_nets(variant, nets, {r: KINDS[p[0]] for r, p in parts.items()})
    at = {node: name for name, nodes in nets.items() for node in nodes}
    for pin, want in spec.nets(variant).items():
        have = at.pop(pin, None)
        if have != want and not (want is None and (have or '').startswith('unconnected-')):
            errors.append(f'{variant}: {pin} is on {have}, the specification says {want}')
    errors += [f'{variant}: unexpected pin {pin}' for pin in at]
    if (want := {r: (p['MPN'], p['Manufacturer'], p['LCSC'], p['footprint']) for r, p in spec.placed(variant).items()}) != parts:
        errors.append(f'{variant}: parts differ from the specification: {sorted(set(parts.items()) ^ set(want.items()))}')
    have = {r: p[:3] for r, p in parts.items()} | {r: tuple(p[f] for f in FIELDS) for r, p in spec.EXTRAS.items()}
    if (listed := inventory(variant)) != have:
        errors.append(f'{variant}: parts differ from the inventory: {sorted(set(have.items()) ^ set(listed.items()))}')
    return errors


def move(node, net):
    """Mutation: put one pin on another net. Nets are named by one of their pins."""
    def change(nets):
        target = next(k for k, v in nets.items() if net in v or k == net)
        for nodes in nets.values():
            nodes.discard(node)
        nets[target].add(node)
    return change


def swap(ref):
    def change(nets):
        a, b = (next(k for k, v in nets.items() if (ref, p) in v) for p in '12')
        nets[a].remove((ref, '1')), nets[b].remove((ref, '2')), nets[a].add((ref, '2')), nets[b].add((ref, '1'))
    return change


def join(a, b):
    def change(nets):
        x, y = (next(k for k, v in nets.items() if n in v) for n in (a, b))
        nets[x] |= nets.pop(y)
    return change


# rule: (expected finding, change to the 3U netlist)
MUTATIONS = {
    'an unused NOISE2 pin off ground': (r'NOISE2 pin 4 is on \+5V', move(('U1', '4'), ('U1', '1'))),
    'another unused NOISE2 pin off ground': (r'NOISE2 pin 6 is on', move(('U1', '6'), ('U1', '3'))),
    'swapped NOISE2 outputs': (r'NOISE2 white output: expected one 5.6k', lambda n: (move(('U1', '3'), ('C8', '1'))(n), move(('U1', '7'), ('R2', '1'))(n))),
    'a capacitor from NOISE2 pin 7 to ground': (r'NOISE2 pink output: .*C6', move(('C6', '1'), ('U1', '7'))),
    'swapped jacks': (r'WHITE: NOISE2 pin 3 does not feed', lambda n: (move(('J1', 'T'), ('R14', '2'))(n), move(('J2', 'T'), ('R13', '2'))(n))),
    'two outputs joined': (r'WHITE J1: expected one 1k', join(('J1', 'T'), ('J2', 'T'))),
    'BROWN fed from PINK': (r'BROWN from the WHITE amplifier: expected one 1u', move(('C12', '1'), ('U2', '7'))),
    'BROWN tapped at the WHITE jack': (r'BROWN from the WHITE amplifier: expected one 1u', move(('C12', '1'), ('J1', 'T'))),
    'BLUE fed from WHITE': (r'BLUE from the PINK amplifier: expected one 1n', move(('C10', '1'), ('U2', '1'))),
    'BLUE tapped at the PINK jack': (r'BLUE from the PINK amplifier: expected one 1n', move(('C10', '1'), ('J2', 'T'))),
    'WHITE feedback after the 1k': (r'WHITE feedback, before the 1k', move(('R4', '1'), ('J1', 'T'))),
    'WHITE compensation to ground': (r'WHITE feedback, before the 1k: the 100p', move(('C16', '1'), 'GND')),
    'PINK feedback after the 1k': (r'PINK feedback, before the 1k', move(('R7', '1'), ('J2', 'T'))),
    'BLUE feedback capacitor on another output': (r'BLUE feedback, before the 1k', move(('C11', '1'), ('U2', '7'))),
    'swapped op amp inputs': (r'WHITE: NOISE2 pin 3 does not feed', lambda n: (move(('U2', '2'), ('R3', '1'))(n), move(('U2', '3'), ('R5', '1'))(n))),
    'an inverting stage off ground': (r'BROWN: the non-inverting input is on', move(('U2', '12'), ('U2', '14'))),
    '+5 V from VCC': (r'\+5 V supply', join(('U3', '1'), ('U2', '4'))),
    '+5 V used elsewhere': (r'\+5 V supply, output: \+5V holds', move(('R5', '2'), ('U3', '1'))),
    'swapped regulator pins': (r'U3 pin 1 is on', lambda n: (move(('U3', '1'), ('R1', '2'))(n), move(('U3', '8'), ('C4', '1'))(n))),
    'a regulator common pin off ground': (r'U3 pin 6 is on', move(('U3', '6'), ('U3', '8'))),
    'no filter before the regulator': (r'\+5 V supply: the filter feeds', move(('U3', '8'), ('U2', '4'))),
    'a reversed Schottky on +12 V': (r'\+12 V entry: D1 is reversed', swap('D1')),
    'a reversed Schottky on -12 V': (r'-12 V entry: D2 is reversed', swap('D2')),
    'swapped header rails': (r'entry: D[12] is reversed', lambda n: [
        (move(('P1', a), ('D1', '2'))(n), move(('P1', b), ('D2', '1'))(n)) for a, b in (('1', '9'), ('2', '10'))]),
    'a header ground pin on a rail': (r'header ground pins', move(('P1', '3'), ('P1', '1'))),
    'swapped op amp supplies': (r'U2 supply pins are wrong', lambda n: (move(('U2', '4'), 'VEE')(n), move(('U2', '11'), 'VCC')(n))),
    'a connected output switch contact': (r'J3: switch contact is on', move(('J3', 'TN'), ('J2', 'T'))),
    'a sleeve off ground': (r'J4: sleeve is on', move(('J4', 'S'), ('J3', 'T'))),
    'a missing decoupling capacitor': (r'VEE has 0 decoupling', move(('C15', '2'), 'GND')),
}


def mutate() -> int:
    variant = 'tzdm-noise-3u'
    clean: dict[str, set] = {}
    for pin, net in spec.nets(variant).items():
        clean.setdefault(net or f'unconnected-({pin[0]}-{pin[1]})', set()).add(pin)
    assert not check_nets(variant, clean)
    for label, (pattern, change) in MUTATIONS.items():
        nets = {k: set(v) for k, v in clean.items()}
        change(nets)
        found = [e for e in check_nets(variant, nets) if re.search(pattern, e)]
        if not found:
            print(f'FAIL accepts {label}: {check_nets(variant, nets)}')
            return 1
        print(f'PASS rejects {label}: {found[0]}')
    # The same rules on edited schematic files, to prove that the KiCad export path reaches them.
    files = {
        'a schematic with an open net': (r'NOISE2 white output', 'noise', '(label "WHITE_RAW"', '(label "OPEN"', 0),
        'a schematic with another resistor': (r'differ from the inventory', 'noise', '"RC1206FR-071KL"', '"RC0603FR-0710KL"', 0),
    }
    for label, (pattern, sheet, old, new, nth) in files.items():
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(REPO / 'hardware', Path(d) / 'hardware', ignore=shutil.ignore_patterns('fab', 'assembly', 'drawings', '*.glb'))
            path = Path(d) / f'hardware/shared/{sheet}.kicad_sch'
            pieces = path.read_text().split(old)
            path.write_text(old.join(pieces[:nth + 1]) + new + old.join(pieces[nth + 1:]))
            found = [e for e in check(Path(d), variant, erc=False) if re.search(pattern, e)]
        if not found:
            print(f'FAIL accepts {label}')
            return 1
        print(f'PASS rejects {label}: {found[0][:160]}')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--mutate', action='store_true')
    a = ap.parse_args()
    if (v := kicad('version')) != KICAD:
        raise SystemExit(f'requires KiCad {KICAD}, found {v}')
    with ThreadPoolExecutor() as pool:
        errors = [e for found in pool.map(lambda v: check(REPO, v), spec.VARIANTS) for e in found]
    for e in errors:
        print('FAIL', e)
    if errors:
        return 1
    print(f'PASS schematics: {len(spec.VARIANTS)} variants, ERC empty, circuit rules, specification and inventory agree')
    return mutate() if a.mutate else 0


if __name__ == '__main__':
    raise SystemExit(main())
