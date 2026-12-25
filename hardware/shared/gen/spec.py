"""The circuit: one noise sheet, one +5 V sheet and one power entry sheet. Both variants use the same circuit; only
the power header differs.

This is the only maintained electrical source. Every pin of every part is listed; None is a deliberate no-connect.
Orderable identities live here once; the evidence for them is in the component owner bundles.
"""
from __future__ import annotations

from core import Instance, Part, Sheet, designator

LIB = 'tzdm-noise'
JACK_FP = 'Jack_3.5mm_HOAUC_PJ301CM'
PLAIN_FP, SHROUDED_FP = 'PinHeader_2x05_P2.54mm_Vertical', 'IDC-Header_2x05_XUNPU_Vertical'
SOCKET_FP = 'DIP-8_Socket_CONNFLY_DS1001_W7.62mm'
HEADER_FPS = (PLAIN_FP, SHROUDED_FP)
THROUGH_HOLE = (JACK_FP, SOCKET_FP, *HEADER_FPS)       # their pads go through the board
GND, VCC, VEE, P5V = 'GND', 'VCC', 'VEE', '+5V'
GLOBAL = (GND, VCC, VEE, P5V)
JACKS = {'J1': 'WHITE', 'J2': 'PINK', 'J3': 'BLUE', 'J4': 'BROWN'}

# kind: (symbol, prefix, value, footprint, MPN, manufacturer, LCSC code; empty = none)
LINES = {
    'jack': ('PJ301CM', 'J', 'PJ301CM', JACK_FP, 'HYCW-PJ301CM-146B', 'HOAUC', 'C56407603'),
    'noise': ('NOISE2', 'U', 'NOISE2', SOCKET_FP, 'NOISE2', 'Electric Druid', ''),
    'opamp': ('OPA4197IPWR', 'U', 'OPA4197IPWR', 'TSSOP-14_4.4x5mm_P0.65mm', 'OPA4197IPWR', 'Texas Instruments', 'C2057327'),
    'regulator': ('UA78L05ACDR', 'U', 'UA78L05ACDR', 'SOIC-8_3.9x4.9mm_P1.27mm', 'UA78L05ACDR', 'Texas Instruments', 'C87360'),
    'schottky': ('D_Schottky', 'D', 'SS14', 'D_SMA', 'SS14-E3/61T', 'Vishay', 'C47460'),
    'fuse': ('Polyfuse', 'F', '160mA 30V PTC', 'R_1206_3216Metric', '1206L016WR', 'Littelfuse', 'C151161'),
    'plain': ('Conn_02x05_Odd_Even', 'P', 'PZ254V-12-10P', PLAIN_FP, 'PZ254V-12-10P', 'XFCN', 'C492422'),
    'shrouded': ('Conn_02x05_Odd_Even', 'P', 'IDC2.54-01-05PZS', SHROUDED_FP, 'IDC2.54-01-05PZS', 'XUNPU', 'C7501626'),
    '100': ('R', 'R', '100 1%', 'R_0603_1608Metric', 'RC0603FR-07100RL', 'YAGEO', 'C105588'),
    '5.6k': ('R', 'R', '5.6k 1%', 'R_0603_1608Metric', 'RC0603FR-075K6L', 'YAGEO', 'C114627'),
    '10k': ('R', 'R', '10k 1%', 'R_0603_1608Metric', 'RC0603FR-0710KL', 'YAGEO', 'C98220'),
    '15k': ('R', 'R', '15k 1%', 'R_0603_1608Metric', 'RC0603FR-0715KL', 'YAGEO', 'C114661'),
    '33k': ('R', 'R', '33k 1%', 'R_0603_1608Metric', 'RC0603FR-0733KL', 'YAGEO', 'C126359'),
    '47k': ('R', 'R', '47k 1%', 'R_0603_1608Metric', 'RC0603FR-0747KL', 'YAGEO', 'C105579'),
    '1M': ('R', 'R', '1M 1%', 'R_0603_1608Metric', 'RC0603FR-071ML', 'YAGEO', 'C105578'),
    '1k': ('R', 'R', '1k 1%', 'R_1206_3216Metric', 'RC1206FR-071KL', 'YAGEO', 'C131398'),
    '100p': ('C', 'C', '100p 50V C0G', 'C_0603_1608Metric', 'CC0603JRNPO9BN101', 'YAGEO', 'C14665'),
    '1n': ('C', 'C', '1n 50V C0G', 'C_0603_1608Metric', 'CL10C102JB8NNNC', 'Samsung Electro-Mechanics', 'C163508'),
    '10n': ('C', 'C', '10n 50V C0G', 'C_0603_1608Metric', 'GRM1885C1H103JA01D', 'Murata', 'C85973'),
    '100n': ('C', 'C', '100n 50V X7R', 'C_0603_1608Metric', 'CC0603KRX7R9BB104', 'YAGEO', 'C14663'),
    '1u': ('C', 'C', '1u 50V X5R', 'C_0603_1608Metric', 'CL10A105KB8NNNC', 'Samsung Electro-Mechanics', 'C15849'),
    '10u': ('C', 'C', '10u 50V X5R', 'C_1206_3216Metric', 'CL31A106KBHNNNE', 'Samsung Electro-Mechanics', 'C13585'),
}
# Bought parts without a footprint of their own: {reference: fields}. The socket is what the footprint of U1 is drawn for.
EXTRAS = {'XU1': {'value': 'DIP-8 socket', 'MPN': 'DS1001-01-08BT1NSF6X-JKB', 'Manufacturer': 'CONNFLY', 'LCSC': 'C72129',
                  'Role': 'socket of U1, soldered to the U1 footprint'}}
PLUGGED_IN = {'U1': 'XU1'}                                # {chip that is pushed in last: its soldered socket}


def _part(kind: str, ordinal: int, column: float, row: float, pins: dict[str, str | None], role: str, unit: int = 1) -> Part:
    symbol, prefix, value, fp, mpn, maker, lcsc = LINES[kind]
    return Part(symbol, prefix, ordinal, round(38.1 + 50.8 * column, 4), round(38.1 + 45.72 * row, 4), pins, value, f'{LIB}:{fp}',
                {'MPN': mpn, 'Manufacturer': maker, 'LCSC': lcsc, 'Role': role}, unit)


def _flag(ordinal: int, column: float, row: float, net: str) -> Part:
    return Part('PWR_FLAG', '#FLG', ordinal, round(38.1 + 50.8 * column, 4), round(38.1 + 45.72 * row, 4), {'1': net}, 'PWR_FLAG', flag=True)


def _power(header: str) -> Sheet:
    pins = {'1': 'NEG_RAW', '2': 'NEG_RAW', **{str(n): GND for n in range(3, 9)}, '9': 'POS_RAW', '10': 'POS_RAW'}
    return Sheet(f'power-{header}', f'Power entry, {header} header', (
        _part(header, 1, 0, 1, pins, 'Eurorack 10-pin: 1-2 -12 V (red stripe), 3-8 GND, 9-10 +12 V'),
        _part('schottky', 1, 1.5, 0, {'1': 'POS_D', '2': 'POS_RAW'}, '+12 V reverse polarity'),
        _part('fuse', 1, 2.5, 0, {'1': 'POS_D', '2': VCC}, '+12 V resettable fuse'),
        _part('10u', 1, 3.5, 0, {'1': VCC, '2': GND}, 'VCC bulk'),
        _part('schottky', 2, 1.5, 1.5, {'1': 'NEG_RAW', '2': 'NEG_D'}, '-12 V reverse polarity'),
        _part('fuse', 2, 2.5, 1.5, {'1': 'NEG_D', '2': VEE}, '-12 V resettable fuse'),
        _part('10u', 2, 3.5, 1.5, {'1': GND, '2': VEE}, 'VEE bulk'),
        *(_flag(n, n - 0.5, 3, net) for n, net in enumerate((GND, VCC, VEE), 1))))


def _supply() -> Sheet:
    ground = {p: GND for p in '2367'}
    return Sheet('supply-5v', '+5 V supply', (
        _part('100', 1, 0, 0, {'1': VCC, '2': 'REG_IN'}, '+5 V supply filter'),
        _part('1u', 3, 1, 0, {'1': 'REG_IN', '2': GND}, 'regulator input'),
        _part('regulator', 3, 2.5, 0, {'8': 'REG_IN', **ground, '1': P5V, '4': None, '5': None}, '+5 V regulator'),
        _part('10u', 4, 4, 0, {'1': P5V, '2': GND}, '+5 V bulk'),
        _flag(4, 0.5, 1, 'REG_IN')))


# OPA4197 TSSOP-14 sections: (output, inverting, non-inverting)
SECTIONS = {1: ('1', '2', '3'), 2: ('7', '6', '5'), 3: ('8', '9', '10'), 4: ('14', '13', '12')}


def _noise() -> Sheet:
    def amp(unit, colour, column, row, non):
        o, i, p = SECTIONS[unit]
        return _part('opamp', 2, column, row, {o: f'{colour}_DRV', i: f'{colour}_FB', p: non}, 'four output amplifiers', unit)

    def output(n, colour, row):
        return (_part('1k', 12 + n, 6, row, {'1': f'{colour}_DRV', '2': f'{colour}_OUT'}, f'{colour} short protection'),
                _part('jack', n, 6.7, row, {'T': f'{colour}_OUT', 'S': GND, 'TN': None}, f'{colour} out'))
    return Sheet('noise', 'Noise source and output amplifiers', (
        _part('noise', 1, 0.2, 0.5, {'1': P5V, '2': GND, '3': 'WHITE_RAW', '4': GND, '5': GND, '6': GND, '7': 'PINK_RAW', '8': GND},
              'noise generator, in a socket, inserted by hand'),
        _part('100n', 5, 0.2, 1.5, {'1': P5V, '2': GND}, 'U1 decoupling'),
        _part('5.6k', 2, 1.5, 0, {'1': 'WHITE_RAW', '2': 'WHITE_LP'}, 'WHITE low-pass'),
        _part('1n', 6, 2, 0, {'1': 'WHITE_LP', '2': GND}, 'WHITE low-pass'),
        _part('100n', 7, 2.5, 0, {'1': 'WHITE_LP', '2': 'WHITE_IN'}, 'WHITE DC block'),
        _part('1M', 3, 3, 0, {'1': 'WHITE_IN', '2': GND}, 'WHITE bias'),
        amp(1, 'WHITE', 4, 0, 'WHITE_IN'),
        _part('10k', 4, 5, 0, {'1': 'WHITE_DRV', '2': 'WHITE_FB'}, 'WHITE feedback'),
        _part('100p', 16, 4.6, 0, {'1': 'WHITE_DRV', '2': 'WHITE_FB'}, 'WHITE loop compensation'),
        _part('10k', 5, 5.5, 0, {'1': 'WHITE_FB', '2': GND}, 'WHITE gain'),
        *output(1, 'WHITE', 0),
        _part('100n', 8, 2, 1, {'1': 'PINK_RAW', '2': 'PINK_IN'}, 'PINK DC block'),
        _part('1M', 6, 3, 1, {'1': 'PINK_IN', '2': GND}, 'PINK bias'),
        amp(2, 'PINK', 4, 1, 'PINK_IN'),
        _part('33k', 7, 5, 1, {'1': 'PINK_DRV', '2': 'PINK_FB'}, 'PINK feedback'),
        _part('100p', 9, 4.6, 1, {'1': 'PINK_DRV', '2': 'PINK_FB'}, 'PINK low-pass'),
        _part('15k', 8, 5.5, 1, {'1': 'PINK_FB', '2': GND}, 'PINK gain'),
        *output(2, 'PINK', 1),
        _part('1n', 10, 2, 2, {'1': 'PINK_DRV', '2': 'BLUE_IN'}, 'BLUE high-pass, from the PINK amplifier'),
        _part('5.6k', 9, 3, 2, {'1': 'BLUE_IN', '2': 'BLUE_FB'}, 'BLUE high-pass'),
        amp(3, 'BLUE', 4, 2, GND),
        _part('33k', 10, 5, 2, {'1': 'BLUE_DRV', '2': 'BLUE_FB'}, 'BLUE feedback'),
        _part('100p', 11, 4.6, 2, {'1': 'BLUE_DRV', '2': 'BLUE_FB'}, 'BLUE low-pass'),
        *output(3, 'BLUE', 2),
        _part('1u', 12, 2, 3, {'1': 'WHITE_DRV', '2': 'BROWN_IN'}, 'BROWN DC block, from the WHITE amplifier'),
        _part('47k', 11, 3, 3, {'1': 'BROWN_IN', '2': 'BROWN_FB'}, 'BROWN integrator input'),
        amp(4, 'BROWN', 4, 3, GND),
        _part('1M', 12, 5, 3, {'1': 'BROWN_DRV', '2': 'BROWN_FB'}, 'BROWN DC feedback'),
        _part('10n', 13, 4.6, 3, {'1': 'BROWN_DRV', '2': 'BROWN_FB'}, 'BROWN integrator'),
        *output(4, 'BROWN', 3),
        _part('opamp', 2, 0, 3, {'4': VCC, '11': VEE}, 'four output amplifiers', 5),
        _part('100n', 14, 0.5, 3, {'1': VCC, '2': GND}, 'VCC decoupling of U2'),
        _part('100n', 15, 1, 3, {'1': GND, '2': VEE}, 'VEE decoupling of U2')))


SHEETS = (_power('plain'), _power('shrouded'), _supply(), _noise())
VARIANTS = {v: (f'{v}: white, pink, blue and brown noise', tuple(Instance(s, s, {}, {}) for s in (power, 'supply-5v', 'noise')))
            for v, power in (('tzdm-noise-1u', 'power-plain'), ('tzdm-noise-3u', 'power-shrouded'))}


def _parts(variant: str):
    sheets = {s.name: s for s in SHEETS}
    return [(designator(p, inst), inst, p) for inst in VARIANTS[variant][1] for p in sheets[inst.sheet].parts if not p.flag]


def placed(variant: str) -> dict[str, dict]:
    """{reference: {kind fields}} of every part with a footprint, for boards, parts lists and checks."""
    return {ref: dict(value=p.value, footprint=p.footprint.split(':')[1], sheet=inst.sheet, **p.attributes) for ref, inst, p in _parts(variant)}


def header_fp(variant: str) -> str:
    return next(p['footprint'] for p in placed(variant).values() if p['footprint'] in HEADER_FPS)


def nets(variant: str) -> dict[tuple[str, str], str | None]:
    """(reference, pin) to KiCad net name; None is unconnected."""
    return {(ref, pin): net if net is None or net in GLOBAL else f'/{inst.name}/{net}' for ref, inst, p in _parts(variant) for pin, net in p.pins.items()}
