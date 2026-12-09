"""Classifier service: nearest-centroid modulation recognition from I/Q samples."""
from __future__ import annotations

import math

from .common import Problem, Request, number, serve
from .modulation import MODES, generate

MODEL_NAME = 'nearest-centroid-v1'
TRAINING_SNRS_DB = (0, 5, 10, 15, 20, 30)
BLOCKS_PER_CENTROID = 12
TRAINING_SEED = 10_000


def features(samples: list[complex]) -> list[float]:
    """|E[u^2]|, |E[u^4]|, |E[u^8]| of unit phasors u, plus the variance of normalised power."""
    power = sum(abs(z) ** 2 for z in samples) / len(samples)
    if power < 1e-12:
        raise Problem(422, 'zero-energy signal')
    normalised = [z / math.sqrt(power) for z in samples]
    phasors = [z / abs(z) if abs(z) > 1e-12 else 0j for z in normalised]
    moments = [abs(sum(u ** k for u in phasors) / len(phasors)) for k in (2, 4, 8)]
    power_variance = sum((abs(z) ** 2 - 1) ** 2 for z in normalised) / len(normalised)
    return moments + [power_variance]


def train() -> list[tuple[str, list[float]]]:
    centroids = []
    for mode in MODES:
        for snr in TRAINING_SNRS_DB:
            blocks = [features(generate({'modulation': mode, 'snr_db': snr, 'count': 512,
                                         'seed': TRAINING_SEED + i}))
                      for i in range(BLOCKS_PER_CENTROID)]
            centroids.append((mode, [sum(f[j] for f in blocks) / len(blocks) for j in range(4)]))
    return centroids


CENTROIDS = train()


def parse_iq(data: dict) -> list[complex]:
    pairs = data.get('iq')
    if not isinstance(pairs, list) or not 128 <= len(pairs) <= 4096:
        raise Problem(400, 'iq must contain 128..4096 pairs')
    samples = []
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2:
            raise Problem(400, 'iq pair must be [I,Q]')
        i, q = (number(v, -1e6, 1e6, 'IQ value') for v in pair)
        samples.append(complex(i, q))
    return samples


def classify(samples: list[complex]) -> dict:
    f = features(samples)
    distance = {mode: min(sum((a - b) ** 2 for a, b in zip(f, c)) for m, c in CENTROIDS if m == mode)
                for mode in MODES}
    best, second = sorted(distance, key=distance.get)[:2]
    separation = (distance[second] - distance[best]) / (distance[second] + 1e-12)
    return {
        'prediction': best,
        'separation': round(separation, 5),
        'features': [round(x, 6) for x in f],
        'model': MODEL_NAME,
    }


def predict(request: Request) -> tuple[int, dict]:
    return 200, classify(parse_iq(request.body))


ROUTES = {
    ('POST', '/v1/predictions'): predict,
}

if __name__ == '__main__':
    serve('classifier', ROUTES)
