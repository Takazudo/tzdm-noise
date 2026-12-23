"""Noise at the four outputs: a model of the chip's two signals, passed through the circuit's transfer functions.

The generator is written for this project from the maker's description of the algorithm; no line of the chip's program is used.
WHITE is one random bit per 10 us. PINK is a 4-bit number, the sum of 14 bits that change ever more slowly (octaves) and
the white bit, sent to a converter with steps of 2/32 of the supply. Both are held between samples.
"""
from __future__ import annotations

import itertools
import math
from pathlib import Path
import re
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'gen'))
import spec  # noqa: E402

RATE = 100_000            # samples per second
OCTAVES = 14
STEP = 2 / 32             # converter step as a share of the supply
SAMPLES = 1 << 20         # 10.5 s
OVER = 8                  # points per sample, so that the steps between samples reach the clipping check
SEED = 20261223
BAND, SLOPE = (20, 20_000), (100, 10_000)
COLOURS = tuple(spec.JACKS.values())
R_TOL = 0.01
C_TOL = {'C0G': 0.05, 'X7R': 0.10, 'X5R': 0.10}


def value(text: str) -> float:
    number, unit = re.match(r'([\d.]+)([pnukM]?)', text).groups()
    return float(number) * {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'k': 1e3, 'M': 1e6, '': 1}[unit]


def values() -> dict[str, float]:
    return {r: value(p['value']) for r, p in spec.placed('tzdm-noise-1u').items() if r[0] in 'RC'}


def tolerance(ref: str) -> float:
    text = spec.placed('tzdm-noise-1u')[ref]['value']
    return R_TOL if ref[0] == 'R' else C_TOL[text.split()[-1]]


def chip(supply: float = 5.0):
    """(white, pink) in volts, one value per sample."""
    rng = np.random.default_rng(SEED)
    white = rng.integers(0, 2, SAMPLES)
    total, n = white.copy(), np.arange(SAMPLES)
    for k in range(OCTAVES):
        # Octave k takes a new bit every 2^(k+1) samples; the offset 2^k keeps two octaves from changing together.
        turn = (n + (1 << k)) >> (k + 1)
        total += rng.integers(0, 2, turn[-1] + 1)[turn]
    return white * supply, total * STEP * supply


def transfer(f, v: dict[str, float]):
    """{colour: (source, complex gain from the chip pin to the amplifier output)}, ideal amplifiers."""
    s = 2j * math.pi * np.asarray(f, dtype=float)
    par = lambda r, c: r / (1 + s * r * c)
    # WHITE: R2 into C6 parallel to (C7 + R3); the fraction over R3 reaches the amplifier.
    branch = s * v['C7'] / (1 + s * v['C7'] * v['R3'])
    white = 1 / (1 + v['R2'] * (s * v['C6'] + branch)) * branch * v['R3'] * (1 + par(v['R4'], v['C16']) / v['R5'])
    pink = s * v['C8'] * v['R6'] / (1 + s * v['C8'] * v['R6']) * (1 + par(v['R7'], v['C9']) / v['R8'])
    blue = -pink * par(v['R10'], v['C11']) * s * v['C10'] / (1 + s * v['C10'] * v['R9'])
    brown = -white * par(v['R12'], v['C13']) * s * v['C12'] / (1 + s * v['C12'] * v['R11'])
    return {'WHITE': ('white', white), 'PINK': ('pink', pink), 'BLUE': ('pink', blue), 'BROWN': ('white', brown)}


PARTS = {'WHITE': ('R2', 'C6', 'C7', 'R3', 'R4', 'C16', 'R5'), 'PINK': ('C8', 'R6', 'R7', 'C9', 'R8'), 'BLUE': ('C10', 'R9', 'R10', 'C11'), 'BROWN': ('C12', 'R11', 'R12', 'C13')}
FED_BY = {'WHITE': 'WHITE', 'PINK': 'PINK', 'BLUE': 'PINK', 'BROWN': 'WHITE'}


class Model:
    def __init__(self):
        self.volts = dict(zip(('white', 'pink'), chip()))
        self.f = np.fft.rfftfreq(SAMPLES, 1 / RATE)
        self.power = {}
        for name, x in self.volts.items():
            spectrum = np.fft.rfft(x - x.mean()) / SAMPLES * np.sinc(self.f / RATE)      # sinc: held between samples
            self.power[name] = 2 * np.abs(spectrum) ** 2

    def binned(self, points=400):
        """Power per logarithmic bin over the audio band, to make the tolerance sweep quick."""
        inside = (self.f >= BAND[0]) & (self.f <= BAND[1])
        edges = np.geomspace(BAND[0], BAND[1] * (1 + 1e-9), points)
        where = np.digitize(self.f[inside], edges)
        weight = np.bincount(where, minlength=points + 1)
        f = np.bincount(where, self.f[inside], points + 1)
        keep = weight > 0
        return f[keep] / weight[keep], {k: np.bincount(where, p[inside], points + 1)[keep] for k, p in self.power.items()}

    def rms(self, v=None) -> dict[str, float]:
        inside = (self.f >= BAND[0]) & (self.f <= BAND[1])
        gains = transfer(self.f[inside], v or values())
        return {c: float(np.sqrt(np.sum(self.power[src][inside] * np.abs(h) ** 2))) for c, (src, h) in gains.items()}

    def slopes(self) -> dict[str, float]:
        """dB per octave of the power density over 100 Hz to 10 kHz, fitted to third-octave bands."""
        inside = (self.f >= SLOPE[0]) & (self.f <= SLOPE[1])
        f, gains = self.f[inside], transfer(self.f[inside], values())
        bands = np.floor(np.log2(f / SLOPE[0]) * 3).astype(int)
        weight = np.bincount(bands)
        out = {}
        for c, (src, h) in gains.items():
            density = np.bincount(bands, self.power[src][inside] * np.abs(h) ** 2) / weight
            out[c] = float(np.polyfit((np.arange(len(weight)) + 0.5) / 3, 10 * np.log10(density), 1)[0])
        return out

    def tolerance(self) -> dict[str, tuple[float, float]]:
        """Lowest and highest level against nominal in dB, over every corner of the parts and a +5 V of 4.75 to 5.25 V."""
        f, power = self.binned()
        base, out = values(), {}
        level = lambda c, v: (lambda src, h: float(np.sum(power[src] * np.abs(h) ** 2)))(*transfer(f, v)[c])
        for c in COLOURS:
            refs = sorted({*PARTS[c], *PARTS[FED_BY[c]]})
            nominal = level(c, base)
            corners = [level(c, base | {r: base[r] * (1 + s * tolerance(r)) for r, s in zip(refs, signs)}) / nominal
                       for signs in itertools.product((-1, 1), repeat=len(refs))]
            out[c] = tuple(10 * math.log10(x) + 20 * math.log10(vdd / 5) for x, vdd in ((min(corners), 4.75), (max(corners), 5.25)))
        return out

    def waveforms(self) -> dict[str, np.ndarray]:
        """Volts at the amplifier outputs with OVER points per sample, for a +5 V of 5 V."""
        n = SAMPLES * OVER
        f, out = np.fft.rfftfreq(n, 1 / (RATE * OVER)), {}
        gains = transfer(f, values())
        source = {k: np.fft.rfft(np.repeat(x, OVER)) for k, x in self.volts.items()}
        for c, (src, h) in gains.items():
            h[0] = 0
            out[c] = np.fft.irfft(source[src] * h, n)
        return out
