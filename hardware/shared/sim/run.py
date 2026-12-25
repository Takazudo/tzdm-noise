#!/usr/bin/env python3
"""Simulate the noise levels and the output amplifiers, and write results.json.

    python3 hardware/shared/sim/run.py            # fetch the TI model if needed, run every gate, write results.json
    python3 hardware/shared/sim/run.py --check    # offline: the recorded results belong to the current circuit

The levels come from noise.py: a model of the chip and ideal amplifiers. ngspice then checks those transfer functions, the
loops, a shorted output and the supplies with the TI op amp model, on a deck built from gen/spec.py. TI's licence does not
allow redistribution, so the op amp model stays in the git-ignored cache and only its URL and hashes are recorded here.
Needs ngspice 42 and numpy.
"""
from __future__ import annotations

import argparse
import cmath
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / 'gen'), str(HERE)]
import spec  # noqa: E402
from verify import NOISE as CHIP, OPA, OPA_VM, OPA_VP, REG  # noqa: E402

if '--check' not in sys.argv:  # the offline check runs in CI without numpy
    import numpy as np
    import noise

VARIANT = 'tzdm-noise-1u'
RESULTS = HERE / 'results.json'
CACHE = ROOT / '.circuit-cache/models/SBOMA34'
MODEL = {'part': 'OPA4197IPWR (the model covers OPAx197)', 'title': 'TI OPAx197 PSpice Model (Rev. D), Final 1.3',
         'url': 'https://www.ti.com/lit/zip/SBOMA34',
         'zip_sha256': '9e55fcaa23d54cee025dda3fa9872b11c41c531f82e0802c2b93d51e943666e5',
         'file': 'OPAx197.LIB', 'file_sha256': 'fc5b020e63346e511bd808bf41c856b0150b000bcf8a41fe00eeececb1f422a5'}
# The model's noise generators have zero DC, AC and transient output but stall ngspice's operating point search.
NOISE = re.compile(r'(?s)\.SUBCKT VNSE_OPAx197 1 2 PARAMS: FLW=0\.1 GLF=0\.1352 RNV=35\.8\n.*?\.ENDS  VNSE_OPAx197')
NOISELESS = '.SUBCKT VNSE_OPAx197 1 2 PARAMS: FLW=0.1 GLF=0.1352 RNV=35.8\nVNOISELESS 1 2 0\n.ENDS  VNSE_OPAx197'

VOS_MAX, IB_MAX = 100e-6, 20e-12         # OPA4197 limits at 25 C (SBOS737)
SWING = 0.5                               # OPA4197 output to rail into 2 k, 25 C maximum
IQ_MAX = 4 * 1.5e-3                       # four amplifiers, full temperature range
FUSE_R = 4.5                              # 1206L016 R1max, one hour after reflow or a trip
R_1206_W = 0.25                           # RC1206 rating at 70 C
CHIP_A, REG_A = 10e-3, 6e-3               # budget for NOISE2, whose current has no published figure; UA78L05 bias current maximum
REG_MIN_IN, REG_THETA = 7.0, 115          # UA78L05AC recommended minimum input (its dropout is 1.7 V typical); SOIC-8 K/W
LEAK_OHM = {'100n': 5e9, '1u': 500e6}     # insulation resistance: CC0603KRX7R9BB104, and 500 ohm-farad for CL10A105KB8NNNC
CABLES = (0, 100e-12, 330e-12, 1e-9, 3.3e-9, 10e-9)
COLOURS = {colour: jack for jack, colour in spec.JACKS.items()}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def circuit_digest() -> str:
    """Hash of everything the results are built from: values, nets, models and these scripts."""
    parts = {r: p['value'] for r, p in spec.placed(VARIANT).items()}
    nets = sorted((r, p, n or '') for (r, p), n in spec.nets(VARIANT).items())
    return sha(json.dumps([parts, nets, MODEL['file_sha256'], *(sha((HERE / f).read_bytes()) for f in ('diodes.lib', 'noise.py', 'run.py'))]).encode())


def model() -> Path:
    zipped = CACHE / 'SBOMA34.zip'
    if not zipped.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(MODEL['url'], headers={'User-Agent': 'Mozilla/5.0'})
        data = urllib.request.urlopen(request, timeout=60).read()
        if sha(data) == MODEL['zip_sha256']:
            zipped.write_bytes(data)
    else:
        data = zipped.read_bytes()
    if sha(data) != MODEL['zip_sha256']:
        raise SystemExit('NOT RUN: the TI model archive differs from the recorded hash; review the new revision')
    text = zipfile.ZipFile(io.BytesIO(data)).read(MODEL['file'])
    if sha(text) != MODEL['file_sha256']:
        raise SystemExit('NOT RUN: the TI model file differs from the recorded hash')
    patched, count = NOISE.subn(NOISELESS, text.decode('latin-1').replace('\r\n', '\n'))
    if count != 1:
        raise SystemExit('NOT RUN: the noise generator patch does not apply')
    out = CACHE / 'patched.lib'
    out.write_text(patched, encoding='latin-1')
    return out


def node(net: str | None) -> str:
    return '0' if net == spec.GND else re.sub(r'\W+', '_', net or 'nc').strip('_').lower()


def drive(colour: str) -> str:
    return node(f'/noise/{colour}_DRV')


def deck(library: Path, control: str, rail=12.0, source=('0', '0'), loads=None, loop=None) -> str:
    """source: AC amplitude of the chip's white and pink pins; loads: {jack: (ohm, farad)}; loop: colour whose amplifier gets the
    loop-gain injection sources. The regulator is its output voltage and its input current."""
    placed, nets = spec.placed(VARIANT), spec.nets(VARIANT)
    at = lambda ref, pin: node(nets[ref, pin])
    lines = [f'* {VARIANT}', f'.include "{library}"', f'.include "{HERE / "diodes.lib"}"',
             # Gear: trapezoidal integration collapses on the model's 1 F internal nodes (found in tzdm-ao).
             '.options method=gear abstol=1e-10']
    for ref, p in placed.items():
        kind = p['MPN']
        if kind == 'HYCW-PJ301CM-146B':
            ohm, farad = (loads or {}).get(ref, (100e3, 0))
            lines.append(f'RL{ref} {at(ref, "T")} 0 {ohm:g}')
            if farad:
                lines.append(f'CL{ref} {at(ref, "T")} 0 {farad:g}')
        elif p['footprint'] in spec.HEADER_FPS:
            lines += [f'VRAIL{pin} {at(ref, pin)} 0 DC {dc}' for pin, dc in (('9', rail), ('1', -rail))]
        elif kind == 'NOISE2':
            lines += [f'VWHITE {at(ref, CHIP["white"])} 0 DC 2.5 AC {source[0]}', f'VPINK {at(ref, CHIP["pink"])} 0 DC 2.3 AC {source[1]}']
        elif kind == 'UA78L05ACDR':
            lines += [f'VREG {at(ref, REG["out"])} 0 DC 5', f'IREG {at(ref, REG["in"])} 0 DC {CHIP_A + REG_A:g}']
        elif kind == 'OPA4197IPWR':
            for s, (o, i, q) in OPA.items():
                own = f'{at(ref, o)}_amp' if loop and at(ref, o) == drive(loop) else None
                lines.append(f'X{s} {at(ref, q)} {at(ref, i)} {at(ref, OPA_VP)} {at(ref, OPA_VM)} {own or at(ref, o)} OPAx197')
                if own:
                    lines += [f'VINJ {own} {at(ref, o)} DC 0 AC 1', f'IINJ 0 {at(ref, o)} DC 0 AC 0']
        elif kind == 'SS14-E3/61T':
            lines.append(f'D{ref} {at(ref, "2")} {at(ref, "1")} D_SS14_TYP')
        elif kind == '1206L016WR':
            lines.append(f'R{ref} {at(ref, "1")} {at(ref, "2")} {FUSE_R}')
        elif ref[0] in 'RC':
            lines.append(f'{ref} {at(ref, "1")} {at(ref, "2")} {noise.value(p["value"]):g}')
        else:
            raise SystemExit(f'no model for {ref} {kind}')
    return '\n'.join([*lines, '.control', 'set numdgt=12', control, '.endc', '.end']) + '\n'


def spice(text: str) -> list[list[list[float]]]:
    """Rows of numbers of every out* file that the deck wrote with wrdata."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / '.spiceinit').write_text('set ngbehavior=psa\nset num_threads=1\nset noaskquit\n')
        (Path(d) / 'deck.cir').write_text(text)
        r = subprocess.run(['ngspice', '-b', 'deck.cir'], cwd=d, capture_output=True, text=True, timeout=300, env=dict(os.environ, HOME=d))
        files = sorted(Path(d).glob('out*'))
        if not files or re.search(r'(?m)^Error|Timestep too small|aborted', r.stdout + r.stderr):
            raise RuntimeError('ngspice failed:\n' + (r.stdout + r.stderr)[-2500:])
        return [[[float(v) for v in line.split()] for line in f.read_text().splitlines() if line.strip()] for f in files]


def supplies(library, rail: float) -> dict[str, float]:
    """Settled supply voltages and header currents after the rails rise in 1 ms."""
    names = {'vcc': 'v(vcc)', 'vee': 'v(vee)', 'reg_in': f'v({node(spec.nets(VARIANT)["U3", REG["in"]])})', 'i+12': 'i(vrail9)', 'i-12': 'i(vrail1)'}
    for step in ('10u', '7u', '4u', '2u'):          # the model sometimes needs another time grid to converge
        text = re.sub(r'(?m)^(VRAIL.*) DC (\S+)$', r'\1 PWL(0 0 1m \2)', deck(library, f'tran {step} 8m uic\nwrdata out ' + ' '.join(names.values()), rail=rail))
        try:
            return dict(zip(names, spice(text)[0][-1][1::2]))          # wrdata repeats the time before every value
        except RuntimeError as problem:
            failure = problem
    raise failure


def loop_gain(library, colour, cable):
    """(phase margin, crossover) by Middlebrook's double injection at the amplifier output."""
    d = drive(colour)
    # Voltage injection gives Tv from the two sides of VINJ, current injection gives Ti from the two currents.
    control = (f'ac dec 100 1k 100meg\nlet tv=-v({d}_amp)/v({d})\nwrdata out1 tv\n'
               f'alter vinj ac=0\nalter iinj ac=1\nac dec 100 1k 100meg\nlet ti=-i(vinj)/(i(vinj)+1)\nwrdata out2 ti')
    v, i = spice(deck(library, control, loads={COLOURS[colour]: (100e3, cable)}, loop=colour))
    phase, last = 0.0, None
    for (f, a, b), (_, c, e) in zip(v, i):
        tv, ti = complex(a, b), complex(c, e)
        t = (tv * ti - 1) / (tv + ti + 2)
        phase = cmath.phase(t) if last is None else phase + cmath.phase(t / last)
        last = t
        if abs(t) < 1:
            return math.degrees(phase) + 180, f
    raise RuntimeError('no crossover')


def response(library, source, short=None):
    """(frequencies, {colour: complex gain}) from one chip pin to the four amplifier outputs, 20 Hz to 20 kHz."""
    names = ' '.join(f'v({drive(c)})' for c in COLOURS)
    rows = spice(deck(library, f'ac dec 20 20 20k\nwrdata out {names}', source=('1', '0') if source == 'white' else ('0', '1'),
                      loads={COLOURS[short]: (1e-3, 0)} if short else None))[0]
    return [r[0] for r in rows], {c: [complex(r[3 * n + 1], r[3 * n + 2]) for r in rows] for n, c in enumerate(COLOURS)}


def dc_error(v) -> dict[str, float]:
    """Worst DC at each jack, 25 C: offset, bias current and capacitor leakage added up without cancelling."""
    leak = lambda ref, volts: volts / LEAK_OHM[spec.placed(VARIANT)[ref]['value'].split()[0]]
    white = (1 + v['R4'] / v['R5']) * (VOS_MAX + v['R3'] * (IB_MAX + leak('C7', 5.25 / 2))) + v['R4'] * IB_MAX
    pink = (1 + v['R7'] / v['R8']) * (VOS_MAX + v['R6'] * (IB_MAX + leak('C8', 5.25 * 7.5 * 2 / 32))) + v['R7'] * IB_MAX
    blue = VOS_MAX + v['R10'] * (IB_MAX + pink / 5e9)          # C10 is C0G; 5 Gohm is far below its limit
    brown = VOS_MAX + v['R12'] * (IB_MAX + leak('C12', white))
    return dict(zip(COLOURS, (white, pink, blue, brown)))


def gates(library: Path | None) -> dict:
    table, chosen = {}, noise.values()

    def gate(name, limit, result, passed, **detail):
        table[name] = {'limit': limit, 'result': result, 'status': 'PASS' if passed else 'FAIL', **detail}
    each = lambda values, form: ', '.join(f'{c} {form.format(x)}' for c, x in values.items())
    model_ = noise.Model()
    waves = model_.waveforms()
    rms = model_.rms()
    limits = {'WHITE': (2.6, 3.2), **{c: (1.3, 1.7) for c in ('PINK', 'BLUE', 'BROWN')}}
    gate('RMS, 20 Hz to 20 kHz, nominal values', 'WHITE 2.6 to 3.2 V; PINK, BLUE, BROWN 1.3 to 1.7 V', each(rms, '{:.2f} V'),
         all(limits[c][0] <= x <= limits[c][1] for c, x in rms.items()))
    spread = model_.tolerance()
    gate('RMS over part tolerances and +5 V of 4.75 to 5.25 V', 'within 1.5 dB of nominal', ', '.join(f'{c} {a:+.2f} to {b:+.2f} dB' for c, (a, b) in spread.items()),
         all(max(abs(a), abs(b)) <= 1.5 for a, b in spread.values()), note='Worst corner of every part at once. Capacitor change with voltage is not included.')
    slopes, want = model_.slopes(), {'WHITE': 0, 'PINK': -3, 'BLUE': 3, 'BROWN': -6}
    gate('Slope, 100 Hz to 10 kHz, per octave', 'WHITE 0, PINK -3, BLUE +3, BROWN -6, each within 0.5 dB', each(slopes, '{:+.2f} dB'),
         all(abs(slopes[c] - want[c]) <= 0.5 for c in want))
    dc = dc_error(chosen)
    gate('DC at each output, calculated, 25 C', '2 mV or less', each({c: x * 1e3 for c, x in dc.items()}, '{:.2f} mV'), max(dc.values()) <= 2e-3,
         note='Op amp offset, bias current and the insulation resistance limits of the capacitors, all added.')
    report = {'99.9 % of samples within (V)': {c: round(float(np.quantile(np.abs(w), 0.999)), 1) for c, w in waves.items()},
              'largest sample in 10.5 s (V)': {c: round(float(np.abs(w).max()), 1) for c, w in waves.items()},
              'RMS without band limit (V)': {c: round(float(w.std()), 2) for c, w in waves.items()}}
    spice_gates = {'Clipping at 11.4 V bus rails': 'under 0.01 % of samples on every output', 'Response of the simulated amplifiers against the ideal ones': 'within 0.1 dB, 20 Hz to 20 kHz',
                   'Loop phase margin, each amplifier, 0 to 10 nF at its jack': '45 degrees or more',
                   'One jack shorted to GND': f'others change by less than 0.1 dB; 1 k below {R_1206_W} W',
                   '+5 V at 10 mA and 11.4 V bus': f'regulator input {REG_MIN_IN:g} V or more'}
    if library is None:
        for name, limit in spice_gates.items():
            table[name] = {'limit': limit, 'result': 'the TI model could not be fetched', 'status': 'NOT RUN'}
        return {'gates': table, 'report': report}
    jobs, pool = {}, ThreadPoolExecutor(os.cpu_count())
    for rail in (11.4, 12.0, 12.6):
        jobs['supplies', rail] = pool.submit(supplies, library, rail)
    for c in COLOURS:
        for cable in CABLES:
            jobs['loop', c, cable] = pool.submit(loop_gain, library, c, cable)
    for source in ('white', 'pink'):
        for short in (None, *COLOURS):
            jobs['response', source, short] = pool.submit(response, library, source, short)
    r = {k: j.result() for k, j in jobs.items()}

    low, high = r['supplies', 11.4], r['supplies', 12.6]
    limit = min(low['vcc'], -low['vee']) - SWING
    share = {c: float(np.mean(np.abs(w) > limit) * 100) for c, w in waves.items()}
    gate(*list(spice_gates.items())[0], each(share, '{:.4f} %'), max(share.values()) < 0.01,
         clip_level=f'{limit:.1f} V: supply at the op amp {low["vcc"]:.2f} / {low["vee"]:.2f} V, minus {SWING} V of output swing')
    error = 0.0
    for source in ('white', 'pink'):
        f, h = r['response', source, None]
        for c, (src, ideal) in noise.transfer(f, chosen).items():
            if src == source:
                error = max(error, *(abs(20 * math.log10(abs(a) / abs(b))) for a, b in zip(h[c], ideal)))
    gate(*list(spice_gates.items())[1], f'{error:.3f} dB', error <= 0.1)
    margins = {k[1:]: v for k, v in r.items() if k[0] == 'loop'}
    (c, cable), (pm, fc) = min(margins.items(), key=lambda kv: kv[1][0])
    gate(*list(spice_gates.items())[2], f'{pm:.1f} degrees', pm >= 45, worst=f'{c}, {cable * 1e9:g} nF, crossover {fc / 1e6:.2f} MHz')
    moved = 0.0
    for source, fed in (('white', ('WHITE', 'BROWN')), ('pink', ('PINK', 'BLUE'))):
        for short in COLOURS:
            for c in fed:
                if c != short:
                    moved = max(moved, *(abs(20 * math.log10(abs(a) / abs(b))) for a, b in zip(r['response', source, short][1][c], r['response', source, None][1][c])))
    watts, peak = max(float(w.var()) for w in waves.values()) / 1e3, max(high['vcc'], -high['vee']) ** 2 / 1e3
    gate(*list(spice_gates.items())[3], f'{moved:.4f} dB; {watts * 1e3:.0f} mW, {peak * 1e3:.0f} mW if the output stood at the rail', moved < 0.1 and peak <= R_1206_W)
    gate(*list(spice_gates.items())[4], f'{low["reg_in"]:.2f} V', low['reg_in'] >= REG_MIN_IN,
         note=f'{CHIP_A * 1e3:.0f} mA for the chip and {REG_A * 1e3:.0f} mA for the regulator. At a 12.6 V bus the regulator turns '
              f'{((high["reg_in"] - 5) * CHIP_A + high["reg_in"] * REG_A) * 1e3:.0f} mW into heat, {((high["reg_in"] - 5) * CHIP_A + high["reg_in"] * REG_A) * REG_THETA:.0f} K above the air.')
    nominal = r['supplies', 12.0]
    report |= {'phase margin (degrees) by cable': {c: {f'{cl * 1e9:g} nF': round(margins[c, cl][0], 1) for cl in CABLES} for c in COLOURS},
               'supply current at 12 V (mA)': {
                   '+12 V, no signal, op amp model typical': round(abs(nominal['i+12']) * 1e3, 1), '-12 V, no signal, op amp model typical': round(abs(nominal['i-12']) * 1e3, 1),
                   '+12 V, budget: data sheet maxima and 10 mA for the chip': round((IQ_MAX + CHIP_A + REG_A) * 1e3, 1), '-12 V, budget': IQ_MAX * 1e3}}
    return {'gates': table, 'report': report}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.check:
        data = json.loads(RESULTS.read_text())
        if data['circuit_sha256'] != circuit_digest():
            print('FAIL the circuit changed after the simulation: run hardware/shared/sim/run.py')
            return 1
        bad = {k: g['status'] for k, g in data['gates'].items() if g['status'] != 'PASS'}
        print(f'FAIL simulation gates {bad}' if bad else f'PASS {len(data["gates"])} recorded simulation gates belong to this circuit')
        return 1 if bad else 0
    try:
        library = model()
    except (OSError, SystemExit) as problem:
        library = None
        print(problem)
    version = re.search(r'ngspice-(\d+)', subprocess.run(['ngspice', '--version'], capture_output=True, text=True).stdout)[1]
    out = {'circuit_sha256': circuit_digest(), 'ngspice': version, 'model': MODEL,
           'generator': f'noise.py, seed {noise.SEED}, {noise.SAMPLES} samples of 10 us', 'model_note': 'The noise generators inside the op amp model are removed for convergence. Schottky diodes are a data-sheet fit. 25 C, typical op amp.',
           **gates(library)}
    RESULTS.write_text(json.dumps(out, indent=2) + '\n')
    for name, g in out['gates'].items():
        print(g['status'], name + ':', g['result'], g.get('worst', ''))
    return 0 if all(g['status'] == 'PASS' for g in out['gates'].values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
