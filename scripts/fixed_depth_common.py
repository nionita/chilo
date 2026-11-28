"""UCI fixed-depth process handling and comparable search measurements."""
from __future__ import annotations

from collections import deque
import hashlib
import json
import math
from pathlib import Path
import queue
import re
import subprocess
import tempfile
import threading
import time

INFO_RE = re.compile(r'^info depth (\d+) score (cp|mate) (-?\d+)(.*)$')
COUNTER_RE = re.compile(r'\b((?:(?:q|cut|nonpv|null|rfp|lmr)[a-z0-9_]*|ttprobes|tthits))\s+(\d+)\b')
OPTION_RE = re.compile(r'^option name (.+?) type (\w+)(.*)$')
LMR_COUNTERS = ('lmr_reductions', 'lmr_researches', 'lmr_in_check', 'lmr_pv_reductions',
                'lmr_pv_researches', 'lmr_passed_pawn_reductions',
                'lmr_passed_pawn_researches', 'lmr_pv_clip_limited')


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return digest.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def validate_options(options):
    if not isinstance(options, dict):
        raise ValueError('options must be a mapping of plain UCI names to values')
    for name, value in options.items():
        if (not isinstance(name, str) or not name.strip() or '\n' in name or '\r' in name or
            not isinstance(value, (str, int, float, bool)) or '\n' in str(value) or '\r' in str(value)):
            raise ValueError('invalid UCI option name/value')
    return dict(options)


def cli_option(value):
    if '=' not in value:
        raise ValueError('option must have the form NAME=VALUE')
    name, value = value.split('=', 1)
    return name, value


def option_mapping(values):
    result = {}
    for item in values:
        name, value = cli_option(item)
        if name in result:
            raise ValueError(f'duplicate option: {name}')
        result[name] = value
    return validate_options(result)


def option_value(value):
    return str(value).lower() if isinstance(value, bool) else str(value)


def validate_advertised(name, value, advertised):
    if name not in advertised:
        raise ValueError(f'engine does not advertise requested option {name}')
    kind, fields = advertised[name]
    text = option_value(value)
    if kind == 'combo':
        choices = re.findall(r' var (.*?)(?= var |$)', fields)
        if text not in choices:
            raise ValueError(f'invalid {name} value {text!r}; allowed: {choices}')
    elif kind == 'spin':
        if not re.fullmatch(r'-?\d+', text):
            raise ValueError(f'invalid integer for {name}')
        for key, compare in [('min', lambda a, b: a < b), ('max', lambda a, b: a > b)]:
            match = re.search(rf' {key} (-?\d+)', fields)
            if match and compare(int(text), int(match[1])):
                raise ValueError(f'{name} outside advertised range')
    elif kind == 'check':
        if text not in ('true', 'false'):
            raise ValueError(f'{name} expects true or false')
    elif kind != 'string':
        raise ValueError(f'unsupported option type for {name}: {kind}')


class SearchError(RuntimeError):
    def __init__(self, message, evidence):
        super().__init__(message)
        self.evidence = evidence


def search(engine_argv, position_cmd, depth, options=None, timeout=60):
    """Fresh process per root; completed target depth or a diagnostic failure."""
    options = validate_options(options or {})
    if depth < 1 or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('depth and timeout must be positive')
    start = time.monotonic()
    deadline = start + timeout
    lines = deque(maxlen=2048)
    events = queue.Queue()
    info = None
    bestmove = None
    with tempfile.TemporaryFile(mode='w+t') as err:
        process = subprocess.Popen([str(p) for p in engine_argv], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=err, text=True, bufsize=1)
        def reader():
            try:
                for line in process.stdout:
                    events.put(line.rstrip('\r\n'))
            finally:
                events.put(None)
        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        def send(command):
            process.stdin.write(command + '\n')
            process.stdin.flush()
        def receive():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f'fixed-depth search exceeded {timeout}s watchdog')
            try:
                line = events.get(timeout=remaining)
            except queue.Empty:
                raise TimeoutError(f'fixed-depth search exceeded {timeout}s watchdog') from None
            if line is None:
                raise RuntimeError('engine exited before completing UCI search')
            lines.append(line)
            if re.search(r'info string .*?(?:invalid|unknown|unsupported|error|failed)', line, re.I):
                raise RuntimeError(f'engine diagnostic: {line}')
            return line
        try:
            send('uci')
            advertised = {}
            while True:
                line = receive()
                match = OPTION_RE.match(line)
                if match:
                    advertised[match[1]] = (match[2], match[3])
                if line == 'uciok':
                    break
            for name, value in options.items():
                validate_advertised(name, value, advertised)
                send(f'setoption name {name} value {option_value(value)}')
            send('ucinewgame')
            send('isready')
            while receive() != 'readyok':
                pass
            send(position_cmd)
            send(f'go depth {depth}')
            while True:
                line = receive()
                match = INFO_RE.match(line)
                if match:
                    tail = match[4]
                    nodes = re.search(r'\bnodes (\d+)', tail)
                    millis = re.search(r'\btime (\d+)', tail)
                    nps = re.search(r'\bnps (\d+)', tail)
                    if nodes and millis:
                        info = {'depth': int(match[1]), 'score_kind': match[2], 'score': int(match[3]),
                                'nodes': int(nodes[1]), 'engine_ms': int(millis[1]),
                                'nps': int(nps[1]) if nps else 0, 'line': line}
                        info.update({key: int(value) for key, value in COUNTER_RE.findall(tail)})
                if line.startswith('bestmove '):
                    bestmove = line.split()[1]
                    break
            if info is None or info['depth'] != depth:
                raise RuntimeError(f'incomplete depth: requested {depth}, got {None if info is None else info["depth"]}')
            send('quit')
            process.wait(timeout=min(5, max(.01, deadline - time.monotonic())))
            if process.returncode:
                raise RuntimeError(f'engine exited with code {process.returncode}')
            info.update(bestmove=bestmove, wall_ms=(time.monotonic() - start) * 1000,
                        applied_options=options, advertised_options=advertised)
            return info
        except Exception as error:
            if process.poll() is None:
                process.kill()
            process.wait()
            thread.join(timeout=2)
            err.seek(0)
            evidence = {'command': [str(p) for p in engine_argv], 'position': position_cmd,
                        'depth': depth, 'options': options, 'last_iteration': info,
                        'stdout_tail': list(lines), 'stderr': err.read(), 'error': str(error)}
            raise SearchError(str(error), evidence) from error
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
            thread.join(timeout=2)
            process.stdin.close()
            process.stdout.close()


def add_totals(totals, record):
    """Sum costs/counters only; scores, depth, NPS and metadata are not additive."""
    for key, value in record.items():
        if key in ('nodes', 'engine_ms', 'wall_ms') or key.startswith(('lmr_', 'q', 'cut', 'null_', 'rfp_')):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                totals[key] = totals.get(key, 0) + value


def compare_records(baseline, candidate):
    if len(baseline) != len(candidate):
        raise ValueError('cannot compare incomplete or unequal position sets')
    total_base = sum(r['nodes'] for r in baseline)
    total_candidate = sum(r['nodes'] for r in candidate)
    rows = []
    for index, (base, cand) in enumerate(zip(baseline, candidate)):
        rows.append({'index': index, 'nodes_delta': cand['nodes'] - base['nodes'],
                     'nodes_ratio': cand['nodes'] / base['nodes'] if base['nodes'] else None,
                     'bestmove_changed': cand['bestmove'] != base['bestmove'],
                     'score_changed': (cand['score_kind'], cand['score']) != (base['score_kind'], base['score'])})
    return {'total_nodes_ratio': total_candidate / total_base if total_base else None,
            'bestmove_changes': sum(r['bestmove_changed'] for r in rows),
            'score_changes': sum(r['score_changed'] for r in rows), 'positions': rows,
            'largest_node_increases': sorted(rows, key=lambda r: r['nodes_delta'], reverse=True)[:10]}
