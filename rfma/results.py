"""Results service: stores analyses in SQLite."""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from pathlib import Path

from .common import Problem, Request, serve

DB_PATH = os.getenv('DB_PATH', 'results.sqlite3')


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH, timeout=2)
    db.execute('CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    return db


def store(request: Request) -> tuple[int, dict]:
    record = request.body
    try:
        uuid.UUID(record['id'])
    except (ValueError, KeyError, TypeError, AttributeError):
        raise Problem(400, 'invalid id')
    with connect() as db:
        try:
            db.execute('INSERT INTO results VALUES (?, ?)', (record['id'], json.dumps(record, allow_nan=False)))
        except sqlite3.IntegrityError:
            raise Problem(409, 'result already exists')
    return 201, record


def lookup(request: Request) -> tuple[int, dict]:
    with connect() as db:
        row = db.execute('SELECT payload FROM results WHERE id = ?', (request.param,)).fetchone()
    if not row:
        raise Problem(404, 'result not found')
    return 200, json.loads(row[0])


ROUTES = {
    ('POST', '/v1/results'): store,
    ('GET', '/v1/results/{id}'): lookup,
}

if __name__ == '__main__':
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    connect().close()
    serve('results', ROUTES)
