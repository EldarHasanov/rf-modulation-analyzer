"""Signal model: modulations, request parameters and I/Q generation."""
from __future__ import annotations

import cmath
import math
import random

from .common import Problem, integer, number

MODES = ('BPSK', 'QPSK', '8PSK', '16QAM')
PSK_ORDER = {'BPSK': 2, 'QPSK': 4, '8PSK': 8}
QAM16_LEVELS = (-3, -1, 1, 3)


def parse_parameters(data: dict) -> dict:
    modulation = data.get('modulation')
    if modulation not in MODES:
        raise Problem(400, 'unsupported modulation')
    return {
        'modulation': modulation,
        'snr_db': number(data.get('snr_db', 15), -10, 40, 'snr_db'),
        'count': integer(data.get('count', 512), 128, 4096, 'count'),
        'seed': integer(data.get('seed', 42), 0, 2**32 - 1, 'seed'),
    }


def generate(params: dict) -> list[complex]:
    """Unit-power symbols with random phase offset and AWGN."""
    rng = random.Random(params['seed'])
    modulation = params['modulation']
    rotation = cmath.exp(1j * rng.uniform(0, 2 * math.pi))
    sigma = math.sqrt(10 ** (-params['snr_db'] / 10) / 2)

    samples = []
    for _ in range(params['count']):
        if modulation == '16QAM':
            symbol = complex(rng.choice(QAM16_LEVELS), rng.choice(QAM16_LEVELS)) / math.sqrt(10)
        else:
            order = PSK_ORDER[modulation]
            symbol = cmath.exp(2j * math.pi * rng.randrange(order) / order)
        noise = complex(rng.gauss(0, sigma), rng.gauss(0, sigma))
        samples.append(symbol * rotation + noise)
    return samples
