"""Signal service: generates I/Q samples for the requested modulation."""
from __future__ import annotations

from .common import Request, serve
from .modulation import generate, parse_parameters


def create_signal(request: Request) -> tuple[int, dict]:
    samples = generate(parse_parameters(request.body))
    return 200, {'iq': [[z.real, z.imag] for z in samples]}


ROUTES = {
    ('POST', '/v1/signals'): create_signal,
}

if __name__ == '__main__':
    serve('signal', ROUTES)
