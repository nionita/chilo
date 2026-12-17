#!/usr/bin/env python3
"""Measure how a ply-dependent futility margin redistributes cuts on saved visits."""

import argparse
from collections import defaultdict
from dataclasses import asdict, dataclass
import gzip
import hashlib
import json
from pathlib import Path


@dataclass
class Counts:
    visits: int = 0
    baseline_cuts: int = 0
    candidate_cuts: int = 0
    cuts_added: int = 0
    cuts_removed: int = 0

    def add(self, baseline, candidate):
        self.visits += 1
        self.baseline_cuts += baseline
        self.candidate_cuts += candidate
        self.cuts_added += candidate and not baseline
        self.cuts_removed += baseline and not candidate


def adjusted_margin(base, ply, pivot, width, strength):
    offset = pivot - ply
    adjustment = strength * abs(offset) // (width + abs(offset))
    return max(0, base + (adjustment if offset >= 0 else -adjustment))


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_windows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        for index, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                fields = ("depth", "ply", "alpha", "static", "margin")
                if not isinstance(row, dict) or any(type(row.get(key)) is not int for key in fields):
                    raise ValueError(f"{', '.join(fields)} must be integers")
                if row["depth"] < 1 or row["ply"] < 0 or row["margin"] < 0:
                    raise ValueError("depth must be positive, and ply and margin nonnegative")
                origin = row.get("origin", "unspecified")
                if not isinstance(origin, str) or not origin.strip():
                    raise ValueError("origin must be a nonempty string")
            except ValueError as error:
                raise ValueError(f"{path}:{index}: {error}") from error
            yield row, origin


class Trial:
    def __init__(self, strength, pivot, width):
        self.strength = strength
        self.pivot = pivot
        self.width = width
        self.total = Counts()
        self.by_origin = defaultdict(Counts)
        self.by_ply = defaultdict(Counts)
        self.by_depth_ply = defaultdict(Counts)
        self.by_pivot_side = defaultdict(Counts)

    def visit(self, row, origin):
        depth, ply, base = row["depth"], row["ply"], row["margin"]
        gap = row["alpha"] - row["static"]
        candidate_margin = adjusted_margin(base, ply, self.pivot, self.width, self.strength)
        baseline, candidate = gap >= base, gap >= candidate_margin
        side = "near" if ply < self.pivot else "far" if ply > self.pivot else "pivot"
        for counts in (self.total, self.by_origin[origin], self.by_ply[ply],
                       self.by_depth_ply[depth, ply], self.by_pivot_side[side]):
            counts.add(baseline, candidate)

    def report(self):
        return {
            "strength": self.strength,
            "overall": asdict(self.total),
            "by_origin": {key: asdict(value) for key, value in sorted(self.by_origin.items())},
            "by_ply": [{"ply": ply, **asdict(value)} for ply, value in sorted(self.by_ply.items())],
            "by_depth_and_ply": [{"depth": depth, "ply": ply, **asdict(value)}
                                 for (depth, ply), value in sorted(self.by_depth_ply.items())],
            "by_pivot_side": {side: asdict(self.by_pivot_side[side]) for side in ("near", "pivot", "far")},
        }


def analyze(path, pivot, width, strengths):
    digest = fingerprint(path)
    trials = [Trial(strength, pivot, width) for strength in strengths]
    for row, origin in read_windows(path):
        for trial in trials:
            trial.visit(row, origin)
    if not trials[0].total.visits:
        raise ValueError(f"{path}: no eligible visits")
    if fingerprint(path) != digest:
        raise ValueError(f"{path}: input changed during analysis")
    return {
        "schema": "chilo.futility_root_distance.v1",
        "windows": {"path": str(path.resolve()), "sha256": digest},
        "pivot_ply": pivot,
        "width": width,
        "trials": [trial.report() for trial in trials],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows", type=Path, required=True, help="Frozen JSONL or JSONL.gz visits")
    parser.add_argument("--pivot-ply", type=int, required=True)
    parser.add_argument("--width", type=int, required=True, help="Transition width in plies")
    parser.add_argument("--strength", type=int, action="append", required=True,
                        help="Maximum margin adjustment in eval units. Repeat for multiple trials.")
    parser.add_argument("--output", type=Path, required=True, help="Path for a new JSON report")
    args = parser.parse_args()
    if args.pivot_ply < 0 or args.width <= 0 or min(args.strength) < 0:
        parser.error("pivot and strengths must be nonnegative and width must be positive")
    if len(set(args.strength)) != len(args.strength):
        parser.error("strength values must be distinct")
    try:
        report = analyze(args.windows, args.pivot_ply, args.width, args.strength)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    except (OSError, EOFError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
