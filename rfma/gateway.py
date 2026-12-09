"""API gateway: public API, orchestration signal -> classifier -> results, web UI."""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request as HttpRequest, urlopen

from .common import Page, Problem, Request, serve
from .modulation import parse_parameters

DOWNSTREAM = ('signal', 'classifier', 'results')
URLS = {name: os.getenv(f'{name.upper()}_URL', f'http://{name}:8000') for name in DOWNSTREAM}

ANALYSIS_BUDGET_S = 8.0
READ_BUDGET_S = 3.0
CALL_TIMEOUT_S = 3.0
FAILURE_THRESHOLD = 3
COOLDOWN_S = 5.0

UI = Page((Path(__file__).parent / 'ui.html').read_bytes())


class CircuitBreaker:
    # closed -> open after FAILURE_THRESHOLD errors -> half-open after COOLDOWN_S.
    # Only network errors, timeouts and 5xx count; 4xx means the service is alive.

    def __init__(self, name: str):
        self.name = name
        self.failures = 0
        self.open_until = 0.0
        self.probing = False
        self._lock = threading.Lock()

    def before_call(self) -> bool:
        with self._lock:
            if self.open_until > time.monotonic() or self.probing:
                raise Problem(503, f'{self.name} circuit open')
            self.probing = self.open_until > 0
            return self.probing

    def after_call(self, failed: bool, probe: bool) -> None:
        with self._lock:
            self.probing = False
            if not failed:
                self.failures, self.open_until = 0, 0.0
                return
            self.failures += 1
            if probe or self.failures >= FAILURE_THRESHOLD:
                self.open_until = time.monotonic() + COOLDOWN_S


BREAKERS = {name: CircuitBreaker(name) for name in DOWNSTREAM}


def call(service: str, path: str, body: dict | None, deadline: float, request_id: str) -> dict:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise Problem(504, 'analysis deadline exceeded')

    breaker = BREAKERS[service]
    probe = breaker.before_call()
    failed = False
    try:
        request = HttpRequest(
            URLS[service] + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers={'Content-Type': 'application/json', 'X-Request-ID': request_id},
        )
        with urlopen(request, timeout=min(remaining, CALL_TIMEOUT_S)) as response:
            return json.load(response)
    except HTTPError as e:
        failed = e.code >= 500
        raise Problem(502 if failed else e.code, f'{service}: HTTP {e.code}') from e
    except (TimeoutError, URLError, OSError, ValueError) as e:
        failed = True
        timed_out = isinstance(e, TimeoutError) or isinstance(getattr(e, 'reason', None), TimeoutError)
        raise Problem(504 if timed_out else 503, f'{service} unavailable') from e
    finally:
        breaker.after_call(failed, probe)


def run_analysis(request: Request) -> tuple[int, dict]:
    params = parse_parameters(request.body)
    deadline = time.monotonic() + ANALYSIS_BUDGET_S
    rid = request.request_id

    signal = call('signal', '/v1/signals', params, deadline, rid)
    prediction = call('classifier', '/v1/predictions', {'iq': signal['iq']}, deadline, rid)
    record = {
        'id': rid,
        'created_at': datetime.now(timezone.utc).isoformat(),
        'parameters': params,
        **prediction,
        'correct': prediction['prediction'] == params['modulation'],
    }
    return 201, call('results', '/v1/results', record, deadline, rid)


def get_analysis(request: Request) -> tuple[int, dict]:
    deadline = time.monotonic() + READ_BUDGET_S
    return 200, call('results', f'/v1/results/{request.param}', None, deadline, request.request_id)


def web_ui(request: Request) -> tuple[int, Page]:
    return 200, UI


ROUTES = {
    ('GET', '/'): web_ui,
    ('GET', '/index.html'): web_ui,
    ('POST', '/v1/analyses'): run_analysis,
    ('GET', '/v1/analyses/{id}'): get_analysis,
}

if __name__ == '__main__':
    serve('gateway', ROUTES, issue_request_ids=True)
