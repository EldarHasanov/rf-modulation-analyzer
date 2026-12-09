"""Smoke tests via gateway. Usage: python tests/smoke.py [base_url]"""
import json
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8080'
MODES = ('BPSK', 'QPSK', '8PSK', '16QAM')


def req(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


PASSED = []


def check(name, condition, detail=''):
    assert condition, f'FAIL {name}: {detail}'
    PASSED.append(name)
    print(f'PASS {name} {detail}', flush=True)


def main():
    status, data = req('/health')
    check('gateway health', status == 200 and data['service'] == 'gateway')

    with urllib.request.urlopen(BASE + '/', timeout=5) as response:
        page = response.read().decode()
    check('web UI', response.status == 200 and 'RF Modulation Analyzer' in page)

    for mode in MODES:
        status, created = req('/v1/analyses', {'modulation': mode, 'snr_db': 25, 'count': 512, 'seed': 42})
        check('analysis ' + mode, status == 201 and created['prediction'] == mode, created.get('prediction', '?'))
        status, stored = req('/v1/analyses/' + created['id'])
        check('persist ' + mode, status == 200 and stored == created)

    status, _ = req('/v1/analyses', {'modulation': 'invalid'})
    check('invalid modulation', status == 400)
    status, _ = req('/v1/analyses', {'modulation': 'BPSK', 'count': 1})
    check('invalid count', status == 400)
    status, _ = req('/v1/analyses/00000000-0000-0000-0000-000000000000')
    check('missing id', status == 404)

    print(f'{len(PASSED)} checks passed')


if __name__ == '__main__':
    main()
