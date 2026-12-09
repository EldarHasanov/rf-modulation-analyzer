"""Usage: python demo.py [MODULATION] [SNR_DB]"""
import json
import sys
import urllib.error
import urllib.request

BASE = 'http://127.0.0.1:8080'


def main():
    params = {
        'modulation': sys.argv[1] if len(sys.argv) > 1 else 'QPSK',
        'snr_db': float(sys.argv[2]) if len(sys.argv) > 2 else 15,
        'count': 512,
        'seed': 42,
    }
    request = urllib.request.Request(BASE + '/v1/analyses', data=json.dumps(params).encode(),
                                     headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            result = json.load(response)
        print(json.dumps(result, indent=2, ensure_ascii=False))

        with urllib.request.urlopen(BASE + '/v1/analyses/' + result['id']) as response:
            print('Saved result verified:', json.load(response) == result)
    except urllib.error.HTTPError as error:
        print('HTTP', error.code, error.read().decode())
        sys.exit(1)


if __name__ == '__main__':
    main()
