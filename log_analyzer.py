#!/usr/bin/env python3
"""
log_analyzer.py

Command-line log analysis tool that reads a log file line-by-line, robustly
parses common and deviating formats, and prints a summary.

Usage:
    python log_analyzer.py <logfile> [--verbose] [--top N]

Implementation guidelines followed:
- Only uses Python standard library.
- Helper functions: parse_timestamp(), parse_response_time(), parse_line().
- Uses regex to parse the "normal" line format, falls back to JSON parsing
  only when a line starts with '{'.
- Collects statistics and keeps up to 20 malformed samples when --verbose.
- Opens files with errors='ignore' to handle encoding issues gracefully.

The tool never crashes on malformed lines and classifies malformed reasons as
empty, timestamp parse error, or other.
"""
from __future__ import annotations
import argparse
import json
import re
from collections import defaultdict, Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Tuple, Dict, Any

# Normal line example:
# 2024-03-15T14:23:01Z 192.168.1.42 GET /api/users 200 142ms
NORMAL_RE = re.compile(r"^(?P<ts>\S+)\s+(?P<ip>\S+)\s+(?P<method>\S+)\s+(?P<path>\S+)\s+(?P<status>\S+)\s+(?P<rt>\S+)(?:\s+(?P<rest>.*))?$")

# Dataclass for endpoint statistics
@dataclass
class EndpointStats:
    count: int = 0
    total_ms: float = 0.0
    min_ms: float = float("inf")
    max_ms: float = 0.0
    error_count: int = 0

    def add(self, ms: float, is_error: bool) -> None:
        self.count += 1
        self.total_ms += ms
        if ms < self.min_ms:
            self.min_ms = ms
        if ms > self.max_ms:
            self.max_ms = ms
        if is_error:
            self.error_count += 1

    def avg(self) -> float:
        return (self.total_ms / self.count) if self.count else 0.0


# Helper: parse timestamps from a variety of formats
def parse_timestamp(ts: str) -> Optional[datetime]:
    """
    Try several timestamp formats and return a datetime or None.
    Accepts ISO-8601 with Z or offset, YYYY/MM/DD HH:MM:SS, DD-Mon-YYYY HH:MM:SS,
    and numeric Unix epoch (seconds or milliseconds).
    """
    if not ts:
        return None
    s = ts.strip().strip('"')
    # ISO 8601 (with Z or offset)
    try:
        if s.endswith('Z'):
            # replace Z with +00:00 for fromisoformat
            return datetime.fromisoformat(s.replace('Z', '+00:00'))
        return datetime.fromisoformat(s)
    except Exception:
        pass

    # Other common human formats
    fmts = ["%Y/%m/%d %H:%M:%S", "%d-%b-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"]
    for f in fmts:
        try:
            return datetime.strptime(s, f)
        except Exception:
            continue

    # Numeric epoch (seconds or milliseconds)
    if re.fullmatch(r"\d+", s):
        try:
            i = int(s)
            # heuristic: > 1e12 -> ms, > 1e9 -> seconds
            if i > 10**12:
                return datetime.fromtimestamp(i / 1000.0)
            if i > 10**9:
                return datetime.fromtimestamp(i)
        except Exception:
            return None
    return None


# Helper: parse response time string to milliseconds
def parse_response_time(rt: Optional[str]) -> Optional[float]:
    """
    Convert response time strings like '142ms', '0.142s', or '142' to float ms.
    Returns None if unparseable.
    """
    if rt is None:
        return None
    s = str(rt).strip().strip('"')
    if s == '-' or s == '':
        return None
    try:
        if s.endswith('ms'):
            return float(s[:-2])
        if s.endswith('s'):
            return float(s[:-1]) * 1000.0
        # plain number assume milliseconds
        return float(s)
    except Exception:
        # Try to extract a numeric portion
        m = re.search(r"([0-9]*\.?[0-9]+)", s)
        if m:
            try:
                return float(m.group(1))
            except Exception:
                return None
        return None


# Helper: parse a single line, return (parsed_dict, error_code)
# parsed_dict keys: timestamp (datetime), ip, method, path, status (int|None), response_time_ms (float)
# error_code is None on success or one of 'empty', 'ts', 'other'
def parse_line(line: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    raw = line.rstrip('\n')
    if not raw.strip():
        return None, 'empty'

    # Try the normal regex first
    m = NORMAL_RE.match(raw)
    if m:
        gd = m.groupdict()
        ts = parse_timestamp(gd.get('ts'))
        if ts is None:
            return None, 'ts'
        rt = parse_response_time(gd.get('rt'))
        if rt is None:
            return None, 'other'
        status_raw = gd.get('status')
        status = None
        try:
            if status_raw and status_raw != '-':
                status = int(status_raw)
        except Exception:
            status = None
        return ({
            'timestamp': ts,
            'ip': gd.get('ip'),
            'method': gd.get('method'),
            'path': gd.get('path'),
            'status': status,
            'response_time_ms': rt,
        }, None)

    # Fallback: if line starts with '{' try JSON parsing
    stripped = raw.lstrip()
    if stripped.startswith('{'):
        try:
            obj = json.loads(stripped)
            ts_raw = obj.get('timestamp') or obj.get('time') or obj.get('ts')
            ts = parse_timestamp(str(ts_raw)) if ts_raw is not None else None
            if ts is None:
                return None, 'ts'
            # response time may be in several fields
            rt = None
            if 'response_time_ms' in obj:
                try:
                    rt = float(obj.get('response_time_ms'))
                except Exception:
                    rt = None
            elif 'response_time' in obj:
                rt = parse_response_time(obj.get('response_time'))
            elif 'rt' in obj:
                rt = parse_response_time(obj.get('rt'))
            if rt is None:
                return None, 'other'
            status = None
            if 'status' in obj:
                try:
                    s = obj.get('status')
                    if s is not None and s != '-':
                        status = int(s)
                except Exception:
                    status = None
            return ({
                'timestamp': ts,
                'ip': obj.get('ip'),
                'method': obj.get('method'),
                'path': obj.get('path'),
                'status': status,
                'response_time_ms': rt,
            }, None)
        except Exception:
            return None, 'other'

    # Unparseable
    return None, 'other'


def analyze(file_path: str, top_n: int = 10, verbose: bool = False) -> int:
    """Analyze the provided log file and print a summary.

    Returns an exit code (0 success, >0 error).
    """
    totals = {
        'total': 0,
        'valid': 0,
        'malformed': 0,
        'empty': 0,
        'ts': 0,
        'other': 0,
    }

    endpoints: Dict[str, EndpointStats] = defaultdict(EndpointStats)
    error_counter = Counter()
    malformed_samples = []

    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as fh:
            for line in fh:
                totals['total'] += 1
                try:
                    parsed, err = parse_line(line)
                except Exception:
                    parsed, err = None, 'other'
                if parsed is None:
                    totals['malformed'] += 1
                    if err == 'empty':
                        totals['empty'] += 1
                    elif err == 'ts':
                        totals['ts'] += 1
                    else:
                        totals['other'] += 1
                    if verbose and len(malformed_samples) < 20:
                        malformed_samples.append(line.strip()[:100])
                    continue

                totals['valid'] += 1
                path = parsed.get('path') or '<unknown>'
                rt = parsed.get('response_time_ms') or 0.0
                status = parsed.get('status')
                is_error = False
                if status is None or (isinstance(status, int) and status >= 400):
                    is_error = True
                endpoints[path].add(rt, is_error)
                if is_error:
                    error_counter[(status, path)] += 1

    except FileNotFoundError:
        print(f"File not found: {file_path}")
        return 2
    except PermissionError:
        print(f"Permission denied reading file: {file_path}")
        return 2
    except Exception as e:
        print(f"Error reading file: {e}")
        return 3

    # Print summary
    total = totals['total']
    print('===== Log Analysis Summary =====')
    print(f"Total lines processed: {total}")
    valid = totals['valid']
    valid_pct = (valid / total * 100.0) if total else 0.0
    malformed = totals['malformed']
    malformed_pct = (malformed / total * 100.0) if total else 0.0
    print(f"Valid lines: {valid} ({valid_pct:.1f}%)")
    print(f"Malformed lines: {malformed} ({malformed_pct:.1f}%)")
    print(f"  - Empty lines: {totals['empty']}")
    print(f"  - Unparseable timestamp: {totals['ts']}")
    print(f"  - Other: {totals['other']}")
    print()

    # Top N slowest endpoints by average response time
    ep_list = [(p, s) for p, s in endpoints.items() if s.count > 0]
    ep_list.sort(key=lambda x: x[1].avg(), reverse=True)
    print(f"Top {top_n} slowest endpoints (avg response time, ms):")
    for path, s in ep_list[:top_n]:
        print(f"{path}: {s.avg():.1f} (count {s.count})")
    if not ep_list:
        print("(no valid endpoints)")
    print()

    # Error rate
    total_errors = sum(s.error_count for s in endpoints.values())
    error_rate = (total_errors / valid * 100.0) if valid else 0.0
    print(f"Error rate: {error_rate:.2f}% (status 4xx/5xx or missing)")
    if error_counter:
        (status, path), cnt = error_counter.most_common(1)[0]
        print(f"Most common error: {status} {path} ({cnt} times)")
    else:
        print("Most common error: (none)")

    if verbose and malformed_samples:
        print('\nMalformed line samples (first 20, truncated to 100 chars):')
        for s in malformed_samples:
            print(f"- {s}")

    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description='Analyze a server log file.')
    parser.add_argument('logfile', help='Path to log file to analyze')
    parser.add_argument('--verbose', '-v', action='store_true', help='Show up to 20 malformed line samples')
    parser.add_argument('--top', '-t', type=int, default=10, help='Top N slowest endpoints to display')
    args = parser.parse_args()
    rc = analyze(args.logfile, top_n=args.top, verbose=args.verbose)
    raise SystemExit(rc)


if __name__ == '__main__':
    main()
