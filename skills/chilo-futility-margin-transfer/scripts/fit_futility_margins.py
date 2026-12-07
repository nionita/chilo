#!/usr/bin/env python3
"""Transfer Chilo futility margins by matching cuts on saved search windows."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import gzip
import hashlib
import json
from pathlib import Path
import subprocess


@dataclass(frozen=True)
class Window:
    opening_group: str
    depth: int
    alpha: int
    fen: str


def load_windows(path, max_depth):
    opener = gzip.open if path.suffix == ".gz" else open
    windows = []
    depths = set()
    with opener(path, "rt", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
                group = row["opening_group"]
                depth, alpha, fen = row["depth"], row["alpha"], row["fen"]
                if type(group) not in (str, int) or not str(group).strip():
                    raise ValueError("opening_group must identify the original opening pair")
                if type(depth) is not int or not 1 <= depth <= max_depth:
                    raise ValueError(f"depth must be within 1–{max_depth}")
                if type(alpha) is not int:
                    raise ValueError("alpha must be an integer score")
                if not isinstance(fen, str) or len(fen.split()) != 6:
                    raise ValueError("fen must be a complete parent FEN")
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{path}:{line_number}: {error}") from error
            windows.append(Window(str(group), depth, alpha, fen))
            depths.add(depth)
    missing = set(range(1, max_depth + 1)) - depths
    if missing:
        raise ValueError(f"{path}: no saved windows at depths {sorted(missing)}")
    return windows


def evaluate(evaluator, weights, fens):
    scores = {}
    for offset in range(0, len(fens), 256):
        batch = fens[offset : offset + 256]
        result = subprocess.run(
            [evaluator, "--weights", weights, *batch],
            check=True, capture_output=True, text=True,
        )
        values = [int(line) for line in result.stdout.splitlines()]
        if len(values) != len(batch):
            raise ValueError(f"{evaluator} returned {len(values)} scores for {len(batch)} positions")
        scores.update(zip(batch, values))
    return scores


def nearest_margin(slacks, target_cuts, inherited):
    """Count cuts at each distinct nonnegative margin and pick the closest rate."""
    frequencies = Counter(slack for slack in slacks if slack >= 0)
    cuts = sum(frequencies.values())
    # alpha - static_eval >= margin. After margin passes a slack value,
    # all windows at that value stop pruning together.
    lower = 0
    options = []
    for upper, frequency in sorted(frequencies.items()):
        margin = min(upper, max(lower, inherited))
        options.append((abs(cuts - target_cuts), abs(margin - inherited), -margin))
        cuts -= frequency
        lower = upper + 1
    margin = max(lower, inherited)
    options.append((target_cuts, abs(margin - inherited), -margin))
    return -min(options)[2]


def group_slacks(windows, reference, candidate):
    grouped = defaultdict(list)
    for window in windows:
        grouped[window.depth].append((window.alpha - reference[window.fen],
                                      window.alpha - candidate[window.fen]))
    return grouped


def fit(windows, margins):
    fitted = []
    for depth, margin in enumerate(margins, 1):
        reference, candidate = zip(*windows[depth])
        target = sum(slack >= margin for slack in reference)
        fitted.append(nearest_margin(candidate, target, margin))
    return fitted


def coverage(windows, margins, fitted, checked):
    report = {}
    for depth, (margin, estimate) in enumerate(zip(margins, fitted), 1):
        reference, candidate = zip(*windows[depth])
        counts = {"windows": len(reference),
                  "reference_cuts": sum(slack >= margin for slack in reference),
                  "candidate_inherited_cuts": sum(slack >= margin for slack in candidate),
                  "candidate_fitted_cuts": sum(slack >= estimate for slack in candidate)}
        if checked is not None:
            counts["candidate_checked_cuts"] = sum(slack >= checked[depth - 1] for slack in candidate)
        report[depth] = counts
    return report


def parse_margins(value):
    try:
        margins = [int(part) for part in value.split(",")]
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected a comma-separated list of integers") from error
    if min(margins) < 0:
        raise argparse.ArgumentTypeError("margins must be nonnegative")
    return margins


def fingerprint(path):
    with path.open("rb") as stream:
        return {"path": str(path), "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", type=Path, required=True, help="Development JSONL or JSONL.gz windows")
    parser.add_argument("--heldout", type=Path, required=True, help="Windows from disjoint opening groups")
    parser.add_argument("--eval-fen", type=Path, required=True, help="Common Chilo evaluator build")
    parser.add_argument("--reference-weights", type=Path, required=True)
    parser.add_argument("--candidate-weights", type=Path, required=True)
    parser.add_argument("--reference-margins", type=parse_margins, required=True, help="Comma-separated, starting at depth 1")
    parser.add_argument("--check-margins", type=parse_margins, help="Also report cut rates for this candidate table")
    parser.add_argument("--output", type=Path, required=True, help="New JSON report")
    args = parser.parse_args(argv)
    margins = args.reference_margins
    checked = args.check_margins
    if checked is not None and len(checked) != len(margins):
        parser.error("--check-margins must cover the same depths as --reference-margins")
    if args.output.exists():
        parser.error(f"output already exists: {args.output}")

    paths = {"development": args.development, "heldout": args.heldout,
             "eval_fen": args.eval_fen, "reference_weights": args.reference_weights,
             "candidate_weights": args.candidate_weights}
    inputs = {name: fingerprint(path) for name, path in paths.items()}
    development = load_windows(args.development, len(margins))
    heldout = load_windows(args.heldout, len(margins))
    development_groups = {window.opening_group for window in development}
    heldout_groups = {window.opening_group for window in heldout}
    overlap = development_groups & heldout_groups
    if overlap:
        parser.error(f"development and held-out windows share {len(overlap)} opening groups")

    fens = sorted({window.fen for window in development + heldout})
    reference = evaluate(args.eval_fen.resolve(), args.reference_weights, fens)
    candidate = evaluate(args.eval_fen.resolve(), args.candidate_weights, fens)
    if inputs != {name: fingerprint(path) for name, path in paths.items()}:
        raise ValueError("a calibration input changed during evaluation")
    dev_slacks = group_slacks(development, reference, candidate)
    fitted = fit(dev_slacks, margins)
    report = {"schema": "chilo.futility_margin_transfer.v1", "inputs": inputs,
              "reference_margins": margins, "fitted_margins": fitted, "checked_margins": checked,
              "development": {"opening_groups": len(development_groups),
                              "by_depth": coverage(dev_slacks, margins, fitted, checked)},
              "heldout": {"opening_groups": len(heldout_groups),
                          "by_depth": coverage(group_slacks(heldout, reference, candidate), margins, fitted, checked)}}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("Fitted margins by depth", *fitted)
    print(f"Report saved to {args.output}")


if __name__ == "__main__":
    main()
