#!/usr/bin/env python3
"""Frozen prepared-run launcher: verify inputs before starting any runner."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def verify(root):
    receipt = json.loads((root / 'preparation.json').read_text())
    for name, expected in receipt['frozen_files'].items():
        path = root / name
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f'frozen input changed or missing: {path}')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['start', 'resume', 'verify', 'dry-run'])
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        receipt = verify(root)
        if args.mode == 'verify':
            print('Frozen inputs verified')
            return 0
        run = root / 'run'
        if args.mode == 'start' and run.exists():
            raise ValueError('run directory already exists; use resume')
        command = receipt['commands']['resume' if args.mode == 'resume' else 'start'][:]
        if args.mode == 'dry-run':
            if receipt['preset'] == 'local-timed':
                command.append('--dry-run')
            else:
                command.append('--validate-only')
        return subprocess.call(command, cwd=root)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'fatal: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
