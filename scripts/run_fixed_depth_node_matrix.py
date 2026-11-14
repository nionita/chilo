#!/usr/bin/env python3
"""Run fixed-depth node-count searches for a configured engine matrix.

Configured candidates share a bounded worker pool.  Results are restart-safe
per engine and intentionally compare tree size, not score quality.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixed_depth_common import (search, sha256, digest, add_totals, compare_records,
                                validate_options, SearchError)

SCHEMA = "chilo.fixed_depth_node_matrix.v1"  # Existing config schema remains accepted.
STATE_SCHEMA = "chilo.fixed_depth_node_matrix_state.v2"


def atomic_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    # Windows Defender/indexing can transiently hold the old checkpoint open.
    # The completed record is already durable, so retry the atomic replacement.
    for attempt in range(20):
        try:
            temporary.replace(path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.25)


def load_fens(path: Path) -> list[str]:
    result: list[str] = []
    for line_number, raw in enumerate(path.read_text().splitlines(), start=1):
        fen = raw.split("#", 1)[0].strip()
        if not fen:
            continue
        if len(fen.split()) < 6:
            raise ValueError(f"{path}:{line_number}: expected a full FEN")
        result.append(fen)
    if not result:
        raise ValueError(f"no FENs in {path}")
    return result


def run_one(engine, weights, fen, depth, options=None, timeout=60):
    return search([str(engine), '--weights', str(weights)], 'position fen ' + fen,
                  depth, options, timeout)


def recover_records(records_path, expected_depth=None, count=None):
    """Recover a checksummed contiguous prefix; only a torn final line is repairable."""
    if not records_path.exists():
        return 0, {}
    totals = {}
    size = 0
    start = 0
    with records_path.open('rb') as stream:
        for line in stream:
            if not line.endswith(b'\n'):
                break
            record = json.loads(line)
            checksum = record.pop('sha256', None)
            if checksum != digest(record) or record.get('index') != start:
                raise ValueError('journal checksum/index mismatch')
            if expected_depth is not None and record.get('depth') != expected_depth:
                raise ValueError('journal contains incomplete/wrong depth')
            add_totals(totals, record)
            size += len(line)
            start += 1
    if count is not None and start > count:
        raise ValueError('journal exceeds frozen position count')
    if records_path.stat().st_size != size:
        with records_path.open('r+b') as stream:
            stream.truncate(size)
    return start, totals


def contract(candidate, root, fens, depth):
    engine = (root / candidate['engine']).resolve()
    weights = (root / candidate['weights']).resolve()
    return {'schema': STATE_SCHEMA, 'candidate': candidate['id'], 'depth': depth,
            'engine': str(engine), 'engine_sha256': sha256(engine),
            'weights': str(weights), 'weights_sha256': sha256(weights),
            'options': validate_options(candidate.get('options', {})),
            'ordered_fens_sha256': digest(fens), 'ordered_fens': fens, 'positions': len(fens),
            'timeout': candidate.get('timeout', 60),
            'runner_sha256': digest([sha256(Path(__file__)),
                                     sha256(Path(__file__).with_name('fixed_depth_common.py'))])}


def preflight(candidate, root, fens, depth, resume):
    identity = contract(candidate, root, fens, depth)
    directory = root / 'run' / candidate['id']
    manifest = directory / 'contract.json'
    if directory.exists():
        if not resume:
            raise ValueError(f'{directory} already exists; use --resume')
        if not manifest.exists():
            raise ValueError('unverified legacy checkpoint: recover with its original frozen runner')
        if json.loads(manifest.read_text()) != identity:
            raise ValueError('fixed-depth recovery contract mismatch')
    elif resume:
        raise ValueError(f'cannot resume missing candidate directory: {directory}')
    return identity


class RunLock:
    """OS-owned lock survives crashes without requiring stale-lock deletion."""
    def __init__(self, path):
        self.path = path
    def __enter__(self):
        self.stream = self.path.open('a+b')
        self.stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                if self.path.stat().st_size == 0:
                    self.stream.write(b'0')
                    self.stream.flush()
                self.stream.seek(0)
                msvcrt.locking(self.stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.stream.close()
            raise ValueError('another matrix runner owns this run') from None
        return self
    def __exit__(self, *args):
        self.stream.close()


def configured_candidates(config: dict[str, Any]) -> list[dict[str, Any]]:
    raw_candidates = config.get("candidates")
    if not isinstance(raw_candidates, list) or len(raw_candidates) < 2:
        raise ValueError("config must contain at least two candidates")

    candidates: list[dict[str, Any]] = []
    candidates_by_id: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(raw_candidates):
        if not isinstance(item, dict):
            raise ValueError(f"candidate {index}: expected an object")
        for key in ("id", "engine", "weights"):
            if not isinstance(item.get(key), str) or not item[key]:
                raise ValueError(f"candidate {index}: {key} must be a non-empty string")
        candidate = {key: item[key] for key in ("id", "engine", "weights")}
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', candidate['id']):
            raise ValueError('candidate id must be filename-safe')
        candidate['options'] = validate_options(item.get('options', {}))
        if candidate["id"] in candidates_by_id:
            raise ValueError(f"duplicate candidate id: {candidate['id']}")
        candidates.append(candidate)
        candidates_by_id[candidate["id"]] = candidate

    # Older packages described sequential two-engine groups.  Preserve their
    # declared order, but intentionally discard the old barriers.
    groups = config.get("groups")
    if groups is None:
        return candidates
    if not isinstance(groups, list):
        raise ValueError("groups must be a list")
    flattened: list[str] = []
    for group_index, group in enumerate(groups):
        if not isinstance(group, list) or not group:
            raise ValueError(f"group {group_index}: expected a non-empty list")
        for candidate_id in group:
            if not isinstance(candidate_id, str) or candidate_id not in candidates_by_id:
                raise ValueError(f"group {group_index}: unknown candidate {candidate_id!r}")
            flattened.append(candidate_id)
    if len(flattened) != len(candidates) or len(set(flattened)) != len(flattened):
        raise ValueError("groups must contain every candidate exactly once")
    return [candidates_by_id[candidate_id] for candidate_id in flattened]


def validate_candidate_artifacts(candidates: list[dict[str, Any]], root: Path) -> None:
    for candidate in candidates:
        candidate_id = candidate["id"]
        engine = root / candidate["engine"]
        weights = root / candidate["weights"]
        if not engine.is_file():
            raise ValueError(f"{candidate_id}: missing engine {engine}")
        if not weights.is_file():
            raise ValueError(f"{candidate_id}: missing weights {weights}")


def run_candidate(candidate, root, fens, depth, resume):
    identity = preflight(candidate, root, fens, depth, resume)
    candidate_id = candidate['id']
    directory = root / 'run' / candidate_id
    directory.mkdir(parents=True, exist_ok=True)
    # A per-candidate lock also protects direct library callers.
    with RunLock(directory / 'owner.lock'):
        return run_candidate_locked(candidate, root, fens, depth, resume, identity, directory)


def run_candidate_locked(candidate, root, fens, depth, resume, identity, directory):
    candidate_id = candidate['id']
    state_path = directory / 'state.json'
    records_path = directory / 'records.jsonl'
    if not resume:
        atomic_json(directory / 'contract.json', identity)
    start, totals = recover_records(records_path, depth, len(fens)) if resume else (0, {})
    state = {'schema': STATE_SCHEMA, 'contract_sha256': digest(identity), 'candidate': candidate_id,
             'depth': depth, 'next_index': start, 'totals': totals}
    atomic_json(state_path, state)
    engine = root / candidate['engine']
    weights = root / candidate['weights']
    with records_path.open('a') as records:
        for index in range(start, len(fens)):
            try:
                if contract(candidate, root, fens, depth) != identity:
                    raise ValueError('frozen inputs changed during run')
                result = run_one(engine, weights, fens[index], depth,
                                 candidate.get('options', {}), candidate.get('timeout', 60))
                record = {'index': index, **result}
                records.write(json.dumps({**record, 'sha256': digest(record)}) + '\n')
                records.flush()
                os.fsync(records.fileno())
                add_totals(totals, result)
                state.update(next_index=index + 1, totals=totals)
                atomic_json(state_path, state)
                print(f'{candidate_id}: {index + 1}/{len(fens)} nodes={totals.get("nodes", 0)}', flush=True)
            except Exception as error:
                atomic_json(directory / 'failure.json', {'index': index, 'error': str(error),
                            'evidence': error.evidence if isinstance(error, SearchError) else None})
                raise
    if contract(candidate, root, fens, depth) != identity:
        raise ValueError('frozen inputs changed during run')
    summary = {**state, 'complete': True, 'positions': len(fens), 'identity': identity}
    atomic_json(directory / 'summary.json', summary)
    return summary


def run_candidate_matrix(
    candidates: list[dict[str, Any]],
    root: Path,
    fens: list[str],
    depth: int,
    resume: bool,
    workers: int,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    summaries: dict[str, dict[str, Any]] = {}
    failures: dict[str, str] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        future_candidates = {
            pool.submit(run_candidate, candidate, root, fens, depth, resume): candidate
            for candidate in candidates
        }
        for future in concurrent.futures.as_completed(future_candidates):
            candidate = future_candidates[future]
            candidate_id = candidate["id"]
            try:
                summaries[candidate_id] = future.result()
                print(f"{candidate_id}: complete", flush=True)
            except Exception as error:
                failures[candidate_id] = f"{type(error).__name__}: {error}"
                print(f"{candidate_id}: failed: {failures[candidate_id]}", file=sys.stderr, flush=True)

    ordered_summaries = [summaries[candidate["id"]] for candidate in candidates if candidate["id"] in summaries]
    ordered_failures = [
        {"candidate": candidate["id"], "error": failures[candidate["id"]]}
        for candidate in candidates
        if candidate["id"] in failures
    ]
    return ordered_summaries, ordered_failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--depth", required=True, type=int)
    parser.add_argument("--workers", required=True, type=int, choices=(1, 2, 3, 4))
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.depth < 1:
        parser.error("--depth must be positive")
    config_path = Path(args.config).resolve()
    root = config_path.parent.parent
    config = json.loads(config_path.read_text())
    if config.get("schema") != SCHEMA:
        raise ValueError("unsupported config schema")
    fens = load_fens(root / config["fen_file"])
    candidates = configured_candidates(config)
    for candidate in candidates:
        candidate["timeout"] = args.timeout
    validate_candidate_artifacts(candidates, root)
    (root / "run").mkdir(parents=True, exist_ok=True)
    with RunLock(root / 'run' / 'owner.lock'):
        # Check every candidate before any worker may start an engine.
        for candidate in candidates:
            preflight(candidate, root, fens, args.depth, args.resume)
        matrix, failures = run_candidate_matrix(candidates, root, fens, args.depth, args.resume, args.workers)
        comparisons = {}
        if not failures:
            records = {}
            for candidate in candidates:
                records[candidate['id']] = [json.loads(line) for line in
                    (root / 'run' / candidate['id'] / 'records.jsonl').read_text().splitlines()]
            baseline = candidates[0]['id']
            comparisons = {candidate['id']: compare_records(records[baseline], records[candidate['id']])
                           for candidate in candidates[1:]}
        atomic_json(root / 'run' / 'matrix-summary.json', {
            'schema': STATE_SCHEMA, 'depth': args.depth, 'workers': args.workers,
            'positions': len(fens), 'complete': not failures, 'candidates': matrix,
            'failures': failures, 'baseline': candidates[0]['id'], 'comparisons': comparisons})

    if failures:
        detail = "; ".join(f"{failure['candidate']}: {failure['error']}" for failure in failures)
        raise RuntimeError(f"candidate failures: {detail}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"fatal: {error}", file=sys.stderr)
        raise SystemExit(1)
