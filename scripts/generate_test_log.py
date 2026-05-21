#!/usr/bin/env python3
"""
generate_test_log.py

Generate a realistic sample.log file with ~1000 lines containing ~90% normal
lines and ~10% deviations as described in the assessment. The script writes to
'sample.log' by default or to a path provided with --output.

Usage:
    python scripts/generate_test_log.py --output sample.log --count 1000

No external dependencies.
"""
from __future__ import annotations
import argparse
import json
import random
import time
from datetime import datetime, timedelta

METHODS = ['GET', 'POST', 'PUT', 'DELETE']
PATHS = [
    '/api/users', '/api/users/1', '/api/users/12', '/api/search', '/api/login',
    '/api/logout', '/api/orders', '/api/orders/123', '/api/notfound', '/static/logo.png'
]
IPS = ['192.168.1.%d' % i for i in range(1, 255)]


def random_timestamp(now: datetime) -> str:
    # Mostly ISO, sometimes other formats, occasionally epoch
    r = random.random()
    if r < 0.8:
        return now.isoformat() + 'Z'
    if r < 0.88:
        return now.strftime('%Y/%m/%d %H:%M:%S')
    if r < 0.94:
        return now.strftime('%d-%b-%Y %H:%M:%S')
    # epoch seconds
    return str(int(now.timestamp()))


def random_response_time() -> str:
    # Mostly ms with ms suffix, sometimes seconds, sometimes plain number
    r = random.random()
    ms = random.expovariate(1/200)  # mean 200ms
    if ms < 1:
        ms = ms + 1
    if r < 0.75:
        return f"{int(ms)}ms"
    if r < 0.9:
        return f"{ms/1000.0:.3f}s"
    return f"{int(ms)}"


def random_status(path: str) -> str:
    # Some endpoints have higher error rates
    if path == '/api/notfound':
        if random.random() < 0.5:
            return '404'
    if path.startswith('/api/login') and random.random() < 0.1:
        return '500'
    if random.random() < 0.02:
        return '-'
    # normal 200 mostly
    r = random.random()
    if r < 0.9:
        return '200'
    if r < 0.95:
        return '404'
    return '500'


def generate_normal_line(now: datetime) -> str:
    ts = random_timestamp(now)
    ip = random.choice(IPS)
    method = random.choice(METHODS)
    path = random.choice(PATHS)
    status = random_status(path)
    rt = random_response_time()
    return f"{ts} {ip} {method} {path} {status} {rt}\n"


def generate_json_line(now: datetime) -> str:
    path = random.choice(PATHS)
    obj = {
        'timestamp': random_timestamp(now),
        'ip': random.choice(IPS),
        'method': random.choice(METHODS),
        'path': path,
        'status': int(random_status(path)) if random_status(path).isdigit() else None,
        'response_time_ms': int(abs(random.gauss(200, 150)))
    }
    return json.dumps(obj) + '\n'


def generate_deviation(now: datetime) -> str:
    r = random.random()
    if r < 0.25:
        # different timestamp format but otherwise normal
        ts = now.strftime('%d-%b-%Y %H:%M:%S')
        return f"{ts} {random.choice(IPS)} {random.choice(METHODS)} {random.choice(PATHS)} {random_status('/api/users')} {random_response_time()}\n"
    if r < 0.45:
        # missing status
        ts = random_timestamp(now)
        return f"{ts} {random.choice(IPS)} {random.choice(METHODS)} {random.choice(PATHS)} - {random_response_time()}\n"
    if r < 0.6:
        # extra fields with quoted referrer and user agent
        ts = random_timestamp(now)
        ua = '"Mozilla/5.0 (compatible; TestBot/1.0)"'
        ref = '"https://example.com/search?q=test results"'
        return f"{ts} {random.choice(IPS)} GET {random.choice(PATHS)} {random_status('/api/users')} {random_response_time()} {ref} {ua}\n"
    if r < 0.75:
        # malformed partial line
        text = 'PARTIAL_LINE ' + ''.join(random.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(10))
        return text + '\n'
    if r < 0.9:
        # JSON line
        return generate_json_line(now)
    # stacktrace-like multiline piece (we'll just produce a single long line)
    return 'Traceback (most recent call last): ' + ' '.join(random.choice(PATHS) for _ in range(5)) + '\n'


def generate_log(output: str = 'sample.log', count: int = 1000, start_time: datetime | None = None) -> str:
    """Generate a log file and write it to `output`. Returns the output path."""
    if start_time is None:
        now = datetime.utcnow()
    else:
        now = start_time
    lines = []
    for i in range(count):
        # advance time slightly
        now = now + timedelta(seconds=random.randint(0, 5))
        if random.random() < 0.90:
            lines.append(generate_normal_line(now))
        else:
            lines.append(generate_deviation(now))

    with open(output, 'w', encoding='utf-8') as fh:
        fh.writelines(lines)
    return output


def main():
    parser = argparse.ArgumentParser(description='Generate a sample log file with mixed content')
    parser.add_argument('--output', '-o', default='sample.log', help='Output log file path')
    # Accept both --count and --lines (and short -n) for user convenience
    parser.add_argument('--count', '--lines', '-n', type=int, default=1000, dest='count', help='Approx number of lines to generate')
    args = parser.parse_args()

    out = generate_log(args.output, args.count)
    print(f"Wrote {args.count} lines to {out}")

if __name__ == '__main__':
    main()
