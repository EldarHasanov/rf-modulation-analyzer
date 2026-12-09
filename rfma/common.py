"""HTTP server, routing and validation shared by all services."""
from __future__ import annotations

import json
import math
import os
import sys
import uuid
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable

MAX_BODY_BYTES = 512_000


class Problem(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def number(value: Any, low: float, high: float, name: str) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not low <= value <= high):
        raise Problem(400, f'{name} must be in [{low}, {high}]')
    return value


def integer(value: Any, low: int, high: int, name: str) -> int:
    if type(value) is not int:
        raise Problem(400, f'{name} must be integer')
    return number(value, low, high, name)


@dataclass
class Request:
    method: str
    path: str
    request_id: str
    body: dict = field(default_factory=dict)
    param: str = ''


@dataclass
class Page:
    content: bytes
    content_type: str = 'text/html; charset=utf-8'


Handler = Callable[[Request], tuple[int, Any]]
Routes = dict[tuple[str, str], Handler]


def _match(routes: Routes, method: str, path: str) -> tuple[Handler, str] | None:
    if (method, path) in routes:
        return routes[method, path], ''
    prefix, _, param = path.rpartition('/')
    handler = routes.get((method, prefix + '/{id}'))
    return (handler, param) if handler and param else None


def serve(service: str, routes: Routes, *, issue_request_ids: bool = False) -> None:
    routes = {('GET', '/health'): lambda req: (200, {'status': 'ok', 'service': service}), **routes}

    class ServiceHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            print(f'{service} {self.headers.get("X-Request-ID", "-")} {fmt % args}', flush=True)

        def _reply(self, status: int, payload: Any, request_id: str) -> None:
            if isinstance(payload, Page):
                content, content_type = payload.content, payload.content_type
            else:
                content = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
                content_type = 'application/json; charset=utf-8'
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('X-Request-ID', request_id)
            self.end_headers()
            self.wfile.write(content)

        def _read_json(self) -> dict:
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= MAX_BODY_BYTES:
                    raise Problem(400, 'invalid body size')
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError
                return data
            except (ValueError, UnicodeError):
                raise Problem(400, 'invalid JSON object')

        def _handle(self) -> None:
            incoming = self.headers.get('X-Request-ID')
            request_id = str(uuid.uuid4()) if issue_request_ids or not incoming else incoming
            try:
                request = Request(self.command, self.path.split('?', 1)[0], request_id)
                if request.method == 'POST':
                    request.body = self._read_json()
                found = _match(routes, request.method, request.path)
                if not found:
                    raise Problem(404, 'route not found')
                handler, request.param = found
                self._reply(*handler(request), request_id)
            except Problem as e:
                self._reply(e.status, {'error': e.message}, request_id)
            except Exception as e:
                print(repr(e), file=sys.stderr, flush=True)
                self._reply(500, {'error': 'internal error'}, request_id)

        do_GET = do_POST = _handle

    port = int(os.getenv('PORT', '8000'))
    print(f'{service} listening on {port}', flush=True)
    ThreadingHTTPServer(('0.0.0.0', port), ServiceHandler).serve_forever()
