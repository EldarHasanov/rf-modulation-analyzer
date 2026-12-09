"""Runs all services as local processes (no Docker) and tests failures and recovery."""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    'signal': 'rfma.generator',
    'classifier': 'rfma.classifier',
    'results': 'rfma.results',
    'gateway': 'rfma.gateway',
}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


ports = {}
while len(set(ports.values())) != len(MODULES):
    ports = {name: free_port() for name in MODULES}
urls = {name: f'http://127.0.0.1:{port}' for name, port in ports.items()}
processes = {}


def start(name, db_path):
    env = dict(os.environ, PORT=str(ports[name]), DB_PATH=db_path,
               SIGNAL_URL=urls['signal'], CLASSIFIER_URL=urls['classifier'], RESULTS_URL=urls['results'])
    processes[name] = subprocess.Popen([sys.executable, '-m', MODULES[name]], cwd=ROOT, env=env,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            with urllib.request.urlopen(urls[name] + '/health', timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(name + ' failed to start')


def stop(name):
    processes[name].terminate()
    processes[name].wait()


def main(tmp):
    db_path = tmp + '/results.sqlite3'
    for name in MODULES:
        start(name, db_path)

    sys.argv = [sys.argv[0], urls['gateway']]
    from smoke import PASSED, check, req, main as smoke_checks
    smoke_checks()
    analysis = {'modulation': 'QPSK', 'snr_db': 25, 'seed': 43}

    stop('classifier')
    for i in range(3):
        status, data = req('/v1/analyses', analysis)
        check(f'outage {i + 1}', status == 503, data['error'])
    status, data = req('/v1/analyses', analysis)
    check('breaker open', status == 503 and 'circuit open' in data['error'], data['error'])

    start('classifier', db_path)
    time.sleep(5.1)
    status, created = req('/v1/analyses', analysis)
    check('half-open recovery', status == 201 and created['prediction'] == 'QPSK')

    stop('results')
    start('results', db_path)
    status, stored = req('/v1/analyses/' + created['id'])
    check('persistence after restart', status == 200 and stored == created)

    print(f'{len(PASSED)} integration checks passed (local HTTP processes)')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        try:
            main(tmp)
        finally:
            for process in processes.values():
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)
