#!/usr/bin/env python3
"""Sample real-game roots for g4t4 piece-value estimates and later search replay."""

import argparse
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import random
import tempfile

import chess.pgn

from fixed_depth_common import digest, sha256


SAMPLE_SCHEMA = "chilo.piece_value_roots.v1"
PHASES = ("opening", "middlegame", "endgame")
SPLITS = ("development", "heldout")
FINISHED_RESULTS = {"1-0", "0-1", "1/2-1/2"}


class MainlineBuilder(chess.pgn.GameBuilder):
    def begin_variation(self):
        return chess.pgn.SKIP


class Reservoir:
    def __init__(self, limit):
        self.items = []
        self.seen = 0
        self.limit = limit

    def add(self, item, rng):
        self.seen += 1
        if len(self.items) < self.limit:
            self.items.append(item)
        else:
            index = rng.randrange(self.seen)
            if index < self.limit:
                self.items[index] = item


def phase(board):
    weights = {chess.KNIGHT: 1, chess.BISHOP: 1, chess.ROOK: 2, chess.QUEEN: 4}
    material = sum(weight * len(board.pieces(kind, color))
                   for kind, weight in weights.items() for color in chess.COLORS)
    if material >= 18:
        return "opening"
    if material >= 7:
        return "middlegame"
    return "endgame"


def opening_key(start, moves):
    if start.fen() == chess.STARTING_FEN:
        return digest(["standard", moves[:8]])
    return digest(["setup", start.epd()])


def game_partition(key, seed):
    return "heldout" if int(digest([seed, key])[:8], 16) % 5 == 0 else "development"


def board_key(fen):
    # Exclude counters and irrelevant en passant fields when detecting duplicates.
    return chess.Board(fen).epd()


def game_roots(game, start, split):
    board = start.copy()
    for ply, move in enumerate(game.mainline_moves()):
        if split == "development":
            eligible = (not board.is_check() and not board.is_capture(move)
                        and not move.promotion and not board.gives_check(move))
        else:
            eligible = any(board.is_capture(candidate) or board.gives_check(candidate)
                           for candidate in board.legal_moves)
        if eligible and not board.is_game_over():
            yield {"ply": ply, "phase": phase(board), "fen": board.fen(en_passant="fen")}
        board.push(move)


def balanced_roots(pools, limit, rng, excluded):
    buckets = []
    for pool in pools.values():
        roots = [row for row in pool.items if board_key(row["fen"]) not in excluded]
        rng.shuffle(roots)
        buckets.append(roots)
    result = []
    while len(result) < limit and any(buckets):
        for bucket in buckets:
            if bucket and len(result) < limit:
                result.append(bucket.pop())
    return result


def sample(sources, positions, heldout_positions, seed):
    rng = random.Random(seed)
    limits = {"development": positions, "heldout": heldout_positions}
    pools = {split: {name: Reservoir(limits[split]) for name in PHASES} for split in SPLITS}
    counts = Counter()
    seen_games = set()
    for source in sources:
        with Path(source["path"]).open(encoding="utf-8-sig") as stream:
            game_number = 0
            while (game := chess.pgn.read_game(stream, Visitor=MainlineBuilder)) is not None:
                game_number += 1
                if game.headers.get("Result") not in FINISHED_RESULTS:
                    counts["unfinished_games"] += 1
                    continue
                if game.errors:
                    raise ValueError(f"{source['path']} game {game_number}: {game.errors[0]}")
                start = game.board()
                if type(start) is not chess.Board or start.chess960 or not start.is_valid():
                    counts["unsupported_or_invalid_games"] += 1
                    continue
                moves = [move.uci() for move in game.mainline_moves()]
                start_fen = start.fen(en_passant="fen")
                game_id = digest([start_fen, moves])
                if game_id in seen_games:
                    counts["duplicate_games"] += 1
                    continue
                seen_games.add(game_id)
                key = opening_key(start, moves)
                split = game_partition(key, seed)
                counts[f"{split}_games"] += 1
                root_pool = Reservoir(5)
                for root in game_roots(game, start, split):
                    root_pool.add(root, rng)
                counts[f"{split}_eligible_roots"] += root_pool.seen
                for root in root_pool.items:
                    ply = root["ply"]
                    root.update(game_id=game_id, opening_id=key, start_fen=start_fen,
                                history=moves[:ply], played_move=moves[ply],
                                source=source["path"], source_game=game_number)
                    pools[split][root["phase"]].add(root, rng)

    heldout = balanced_roots(pools["heldout"], heldout_positions, rng, set())
    heldout_keys = {board_key(root["fen"]) for root in heldout}
    development = balanced_roots(pools["development"], positions, rng, heldout_keys)
    return {"development": development, "heldout": heldout}, dict(counts)


@contextmanager
def fresh_output(output):
    """Publish a complete run only after all its files have been written."""
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staging = Path(temp) / "output"
        staging.mkdir()
        yield staging
        if output.exists():
            raise FileExistsError(output)
        staging.rename(output)


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True) + "\n")


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pgn", type=Path, action="append", required=True)
    parser.add_argument("--seed", type=int, default=20261204)
    parser.add_argument("--positions", type=int, default=20000)
    parser.add_argument("--heldout-positions", type=int, default=4000)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if min(args.positions, args.heldout_positions) < 1:
        parser.error("position counts must be positive")

    try:
        paths = sorted({path.resolve() for path in args.pgn})
        sources = [{"path": str(path), "sha256": sha256(path)} for path in paths]
        with fresh_output(args.output_dir) as output:
            roots, counts = sample(sources, args.positions, args.heldout_positions, args.seed)
            if any(sha256(source["path"]) != source["sha256"] for source in sources):
                raise ValueError("PGN changed while sampling")
            manifest = {"schema": SAMPLE_SCHEMA, "sources": sources, "seed": args.seed,
                        "counts": counts, "splits": {}}
            for split, requested in zip(SPLITS, (args.positions, args.heldout_positions)):
                filename = f"{split}.jsonl"
                write_jsonl(output / filename, roots[split])
                manifest["splits"][split] = {
                    "path": filename, "sha256": sha256(output / filename),
                    "positions": len(roots[split]), "requested": requested,
                    "phase_counts": dict(Counter(row["phase"] for row in roots[split])),
                }
            write_json(output / "manifest.json", manifest)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    for split, details in manifest["splits"].items():
        print(f"{split} positions {details['positions']}/{details['requested']}")


if __name__ == "__main__":
    main()
