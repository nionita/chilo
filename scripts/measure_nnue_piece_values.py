#!/usr/bin/env python3
"""Measure single-piece and balanced-trade effects in raw g4t4 score units."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations, product
import json
from pathlib import Path
import random
from statistics import median, quantiles
import subprocess

import chess

from fixed_depth_common import sha256
from sample_piece_value_roots import SAMPLE_SCHEMA, fresh_output, write_json, write_jsonl


PIECES = "PNBRQ"
TRADES = (("B", "N"), ("R", "NP"), ("R", "BPP"), ("Q", "RB"), ("Q", "RNP"), ("Q", "RR"))
DEVELOP = (185, 760, 760, 1010, 1497)
CLASSIC = (100, 330, 330, 500, 900)
EARLIER_SEE = (100, 350, 350, 550, 1050)
TAIL_THRESHOLD = 1390
BOOTSTRAP_REPLICATES = 500


def perturb(board, removed):
    changed = board.copy(stack=False)
    for square in removed:
        changed.remove_piece_at(square)
    changed.castling_rights = changed.clean_castling_rights()
    if changed.status() & chess.STATUS_INVALID_EP_SQUARE:
        changed.ep_square = None
    if not changed.is_valid() or changed.is_check():
        return None
    return changed.fen(en_passant="fen")


def bundle_squares(board, bundle, color):
    squares_by_kind = []
    for symbol, count in sorted(Counter(bundle).items()):
        squares = board.pieces(chess.Piece.from_symbol(symbol).piece_type, color)
        squares_by_kind.append(combinations(squares, count))
    return [sum(selection, ()) for selection in product(*squares_by_kind)]


def choose_perturbation(board, left, right, color, rng):
    choices = list(product(bundle_squares(board, left, color),
                           bundle_squares(board, right, not color)))
    rng.shuffle(choices)
    for own, opponent in choices:
        fen = perturb(board, own + opponent)
        if fen is not None:
            return fen, own, opponent
    return None


def perturbations(board, rng, counts):
    for left, right in [(piece, "") for piece in PIECES] + list(TRADES):
        kind = "trade" if right else "single"
        for color in (chess.WHITE, chess.BLACK):
            choice = choose_perturbation(board, left, right, color, rng)
            if choice is None:
                counts[f"{kind}_unavailable_or_invalid"] += 1
                continue
            fen, own, opponent = choice
            yield {
                "kind": kind, "pattern": f"{left}:{right}" if right else left,
                "left_color": chess.COLOR_NAMES[color], "fen": fen,
                "left_removed": [chess.square_name(sq) for sq in own],
                "right_removed": [chess.square_name(sq) for sq in opponent],
            }


def evaluate_fens(evaluator, weights, fens):
    scores = {}
    unique = list(dict.fromkeys(fens))
    for start in range(0, len(unique), 256):
        batch = unique[start:start + 256]
        run = subprocess.run([str(evaluator), "--weights", str(weights), *batch],
                             capture_output=True, text=True, timeout=60, check=False)
        if run.returncode:
            raise ValueError(f"eval_fen failed ({run.returncode}): {run.stderr.strip()}")
        lines = run.stdout.splitlines()
        try:
            values = [int(line) for line in lines]
        except ValueError as error:
            raise ValueError("eval_fen returned a non-integer score") from error
        if len(values) != len(batch):
            raise ValueError(f"eval_fen returned {len(values)} scores for {len(batch)} positions")
        scores.update(zip(batch, values))
    return scores


def score_band(score):
    if abs(score) <= 300:
        return "0-300"
    if abs(score) <= 800:
        return "301-800"
    return "801+"


def score_effect(before, after, turn, left_color):
    return before - after if chess.COLOR_NAMES[turn] == left_color else after - before


def measure(roots, evaluator, weights, seed, counts):
    rng = random.Random(seed)
    for start in range(0, len(roots), 64):
        batch = []
        fens = []
        for root in roots[start:start + 64]:
            board = chess.Board(root["fen"])
            if not board.is_valid() or board.is_check():
                raise ValueError(f"invalid development root: {root['fen']}")
            variants = list(perturbations(board, rng, counts))
            batch.append((root, board.turn, variants))
            fens.append(root["fen"])
            fens.extend(row["fen"] for row in variants)
        scores = evaluate_fens(evaluator, weights, fens)
        for root, turn, variants in batch:
            before = scores[root["fen"]]
            for row in variants:
                after = scores[row["fen"]]
                counts[row["kind"]] += 1
                yield dict(row, game_id=root["game_id"], ply=root["ply"], phase=root["phase"],
                           root_fen=root["fen"], before=before, after=after,
                           score_band=score_band(before),
                           delta=score_effect(before, after, turn, row["left_color"]),
                           near_saturation=max(abs(before), abs(after)) >= TAIL_THRESHOLD)


def weighted_median(values, counts):
    size = sum(counts.values())
    lo, hi = (size + 1) // 2, size // 2 + 1
    total = 0
    lower = None
    for value in values:
        total += counts[value]
        if lower is None and total >= lo:
            lower = value
        if total >= hi:
            return (lower + value) / 2
    raise ValueError("empty bootstrap sample")


class EffectStats:
    def __init__(self):
        self.by_game = defaultdict(Counter)
        self.near_saturation = 0

    def add(self, row):
        self.by_game[row["game_id"]][row["delta"]] += 1
        self.near_saturation += row["near_saturation"]

    def summarize(self, rng):
        games = sorted(self.by_game)
        pooled = Counter()
        for effects in self.by_game.values():
            pooled.update(effects)
        values = sorted(pooled)
        sample = list(pooled.elements())
        quartiles = quantiles(sample, n=4, method="inclusive") if len(sample) > 1 else sample * 3
        interval = None
        if len(games) >= 2:
            replicates = []
            for _ in range(BOOTSTRAP_REPLICATES):
                draw = Counter(rng.choices(games, k=len(games)))
                effects = Counter()
                for game, frequency in draw.items():
                    for value, count in self.by_game[game].items():
                        effects[value] += frequency * count
                replicates.append(weighted_median(values, effects))
            bounds = quantiles(replicates, n=40, method="inclusive")
            interval = [bounds[0], bounds[-1]]
        return {"observations": len(sample), "games": len(games), "median": median(sample),
                "iqr": [quartiles[0], quartiles[2]], "game_bootstrap_ci95": interval,
                "near_saturation": self.near_saturation}


def ordering_bounds(table):
    # Conservative bounds for captureOrderScore(), including capture-promotions and king captures.
    lowest, highest = min(table), max(table)
    promotion_low, promotion_high = min(table[1:]), max(table[1:])
    # A promotion capture always starts with a pawn.
    capture_low = 10 * lowest + min(-highest, promotion_low - 2 * table[0])
    capture_high = 10 * highest + max(0, promotion_high - 2 * table[0])
    ranges = {
        "preferred": [1000000, 1000000],
        "good_capture": [900000 + capture_low, 900000 + capture_high],
        "promotion": [875000 + promotion_low, 875000 + promotion_high],
        "first_killer": [850000, 850000],
        "second_killer": [800000, 800000],
        "quiet": [200000, 230000],
        "other_capture": [100000 + capture_low, 100000 + capture_high],
        "qs_capture": [100000 + capture_low, 100000 + capture_high],
        "qs_promotion": [50000 + promotion_low, 50000 + promotion_high],
        "qs_other": [0, 0],
    }
    groups = (("preferred", "good_capture", "promotion", "first_killer", "second_killer",
               "quiet", "other_capture"), ("qs_capture", "qs_promotion", "qs_other"))
    safe = lowest > 0 and all(ranges[upper][0] > ranges[lower][1]
                             for group in groups for upper, lower in zip(group, group[1:]))
    return {"safe": safe, "ranges": ranges}


def build_summary(groups, seed):
    rng = random.Random(seed)
    strata = []
    central = {}
    for (kind, pattern, phase, band), stats in sorted(groups.items()):
        summary = stats.summarize(rng)
        row = dict(summary, kind=kind, pattern=pattern, phase=phase, score_band=band)
        strata.append(row)
        if kind == "single" and phase == "all" and band == "0-300":
            central[pattern] = row
    candidate = None
    missing = [piece for piece in PIECES if piece not in central
               or central[piece]["observations"] < 100 or central[piece]["games"] < 20]
    tables = {"develop": DEVELOP, "classic": CLASSIC, "earlier_see": EARLIER_SEE}
    if not missing:
        candidate = tuple(round(central[piece]["median"]) for piece in PIECES)
        tables["nnue_candidate"] = candidate
    for row in strata:
        if row["kind"] == "trade":
            left, right = row["pattern"].split(":")
            row["implied_delta"] = {}
            for name, table in tables.items():
                values = dict(zip(PIECES, table))
                row["implied_delta"][name] = sum(values[p] for p in left) - sum(values[p] for p in right)
    return {
        "piece_order": list(PIECES), "units": "raw_g4t4_output", "strata": strata,
        "tables": {name: {"values": table, "ordering": ordering_bounds(table),
                          "see_attacker_order_matches_values": list(table) == sorted(table)}
                   for name, table in tables.items()},
        "candidate_insufficient_pieces": missing,
        "candidate_ready_for_replay": candidate is not None and ordering_bounds(candidate)["safe"],
        "near_saturation_threshold": TAIL_THRESHOLD, "bootstrap_replicates": BOOTSTRAP_REPLICATES,
    }


def run(args):
    input_manifest = args.sample_dir / "manifest.json"
    manifest_hash = sha256(input_manifest)
    manifest = json.loads(input_manifest.read_text(encoding="utf-8"))
    if manifest["schema"] != SAMPLE_SCHEMA:
        raise ValueError("unsupported root sample schema")
    development = args.sample_dir / "development.jsonl"
    heldout = args.sample_dir / "heldout.jsonl"
    hashes = {path: sha256(path) for path in (input_manifest, development, heldout,
                                             args.eval_fen, args.weights)}
    if (hashes[input_manifest] != manifest_hash or
            hashes[development] != manifest["splits"]["development"]["sha256"] or
            hashes[heldout] != manifest["splits"]["heldout"]["sha256"]):
        raise ValueError("root sample hash mismatch")

    with development.open(encoding="utf-8") as stream:
        roots = [json.loads(line) for line in stream]
    if not roots or len(roots) != manifest["splits"]["development"]["positions"]:
        raise ValueError("missing or inconsistent development roots")

    counts = Counter()
    groups = defaultdict(EffectStats)

    def summarized_rows():
        for row in measure(roots, args.eval_fen, args.weights, args.seed, counts):
            for phase in ("all", row["phase"]):
                for band in ("all", row["score_band"]):
                    groups[row["kind"], row["pattern"], phase, band].add(row)
            yield row

    with fresh_output(args.output_dir) as output:
        write_jsonl(output / "measurements.jsonl", summarized_rows())
        summary = build_summary(groups, args.seed)
        write_json(output / "summary.json", summary)
        if any(sha256(path) != value for path, value in hashes.items()):
            raise ValueError("input changed while measuring")
        write_json(output / "manifest.json", {
            "schema": "chilo.nnue_piece_values.v1", "seed": args.seed, "counts": dict(counts),
            "inputs": {name: {"path": str(path), "sha256": hashes[path]} for name, path in (
                ("sample", input_manifest), ("development", development), ("step3_roots", heldout),
                ("eval_fen", args.eval_fen), ("weights", args.weights))},
            "outputs": {name: sha256(output / name) for name in ("measurements.jsonl", "summary.json")},
        })
    print(f"Measured {counts['single']} single removals and {counts['trade']} trades")
    print(f"Candidate ready for replay: {summary['candidate_ready_for_replay']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-dir", type=Path, required=True)
    parser.add_argument("--eval-fen", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261204)
    args = parser.parse_args(argv)
    args.sample_dir = args.sample_dir.resolve()
    args.eval_fen = args.eval_fen.resolve()
    args.weights = args.weights.resolve()
    try:
        run(args)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
