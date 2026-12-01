#!/usr/bin/env python3
"""Screen an annotated match PGN for Chilo mistakes and replay the confirmed cases."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, nullcontext
import hashlib
import json
from pathlib import Path
import queue
import random
import re
import sqlite3
import subprocess
import threading

import chess
import chess.pgn
import chess.syzygy


COMMENT = re.compile(r"^([+-]?\d+(?:\.\d+)?|[+-]?(?:M|#)[+-]?\d+)/(\d+)")
NODES = re.compile(r"\bn=(\d+)")
REPLY_BUDGETS = (100_000, 500_000)
SEED = 20261123


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def comment_info(text):
    score = COMMENT.match(text)
    nodes = NODES.search(text)
    if not score or not nodes or int(nodes[1]) <= 0:
        return None
    try:
        cp = round(float(score[1]) * 100)
    except ValueError:
        cp = None
    return {"cp": cp, "depth": int(score[2]), "nodes": int(nodes[1]),
            "raw": score[1]}


def position(board):
    return {"fen": board.root().fen(en_passant="fen"),
            "moves": [move.uci() for move in board.move_stack]}


def restore(record):
    board = chess.Board(record["fen"])
    for move in record["moves"]:
        board.push_uci(move)
    return board


def census(pgn, chilo_name, include_secondary):
    drops, quiet_losses, controls = [], [], []
    with pgn.open() as stream:
        for game_number, game in enumerate(iter(lambda: chess.pgn.read_game(stream), None), 1):
            if game.errors:
                raise ValueError(f"Invalid PGN game {game_number}: {game.errors}")
            if chilo_name not in (game.headers["White"], game.headers["Black"]):
                raise ValueError(f"Missing Chilo in game {game_number}")
            side = game.headers["White"] == chilo_name
            lost = game.headers["Result"] == ("0-1" if side else "1-0")
            board = game.board()
            previous = []
            for node in game.mainline():
                if board.turn == side:
                    before = comment_info(node.comment)
                    reply = node.next()
                    after = comment_info(reply.next().comment) if reply and reply.next() else None
                    if before and reply:
                        drop = (before["cp"] - after["cp"]
                                if after and before["cp"] is not None and after["cp"] is not None
                                else None)
                        mate_drop = (after is not None and after["cp"] is None and
                                     after["raw"].startswith(("-", "M-", "#-")) and
                                     before["cp"] is not None and before["cp"] >= -150)
                        flagged = (drop is not None and before["cp"] >= -150 and drop >= 100) or mate_drop
                        row = {
                            "id": f"g{game_number:03d}-p{board.ply():03d}",
                            "game": game_number, "round": int(game.headers["Round"]),
                            "side": side, "ply": board.ply(), "root": position(board),
                            "current_fen": board.fen(), "played": node.move.uci(),
                            "reply": reply.move.uci(), "played_san": board.san(node.move),
                            "before": before, "after": after, "drop": drop,
                            "warm": previous[-2:],
                        }
                        if lost and include_secondary and not flagged and before["cp"] is not None:
                            prior = comment_info(node.parent.comment)
                            opp = comment_info(reply.comment)
                            if prior and opp and prior["cp"] is not None and prior["cp"] <= 320 and before["cp"] >= -290:
                                opponent_rise = score_value(opp) - prior["cp"]
                                flagged = opponent_rise >= 45 or (drop is not None and drop >= 45)
                        if lost and flagged:
                            row["source"] = "drop"
                            drops.append(row)
                        elif drop is not None and abs(drop) < 40 and -150 <= before["cp"] <= 150:
                            row["source"] = "quiet_loss" if lost else "control"
                            (quiet_losses if lost else controls).append(row)
                    if before:
                        previous.append({"root": position(board), "nodes": before["nodes"]})
                board.push(node.move)
    return drops + sample_games(quiet_losses, 48) + sample_games(controls, 48)


def score_value(info):
    if info["cp"] is not None:
        return info["cp"]
    return -10_000 if "-" in info["raw"] else 10_000


def sample_games(rows, limit):
    shuffled = list(rows)
    random.Random(SEED).shuffle(shuffled)
    result = []
    seen = set()
    for row in shuffled:
        if row["game"] in seen:
            continue
        seen.add(row["game"])
        result.append(row)
        if len(result) >= limit:
            break
    return sorted(result, key=lambda row: (row["game"], row["ply"]))


class Engine:
    """Minimal UCI reader that retains depth-by-depth exact scores and PVs."""

    def __init__(self, path, options, args=()):
        self.proc = subprocess.Popen([str(path), *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, bufsize=1)
        self.lines = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        try:
            self.send("uci")
            advertised = self.until("uciok")
            names = {line.split(" type ", 1)[0][12:] for line in advertised
                     if line.startswith("option name ")}
            if set(options) - names:
                raise ValueError(f"{path}: missing options {set(options) - names}")
            self.identity = next(line[8:] for line in advertised if line.startswith("id name "))
            for name, value in options.items():
                self.send(f"setoption name {name} value {value}")
            self.ready()
        except BaseException:
            self.close()
            raise

    def _read(self):
        for line in self.proc.stdout:
            self.lines.put(line.rstrip())
        self.lines.put(None)

    def send(self, line):
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def until(self, prefix):
        result = []
        while True:
            line = self.lines.get(timeout=180)
            if line is None:
                raise RuntimeError(f"Engine exited while waiting for {prefix}")
            result.append(line)
            if line == prefix or line.startswith(prefix + " "):
                return result

    def ready(self):
        self.send("isready")
        self.until("readyok")

    def reset(self):
        self.send("ucinewgame")
        self.ready()

    def close(self):
        try:
            if self.proc.poll() is None:
                self.send("quit")
                self.proc.wait(timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait()
        finally:
            self.reader.join()
            self.proc.stdin.close()
            self.proc.stdout.close()

    def search(self, board, nodes, side, *, forced=None, trace=False):
        if board.is_game_over(claim_draw=False):
            outcome = board.outcome(claim_draw=False)
            return {"score": {"outcome": 0 if outcome.winner is None else
                              (1 if outcome.winner == side else -1)},
                    "move": None, "pv": [], "nodes": 0, "depth": 0}
        record = position(board)
        suffix = " moves " + " ".join(record["moves"]) if record["moves"] else ""
        self.send("position fen " + record["fen"] + suffix)
        restricted = f" searchmoves {forced}" if forced else ""
        self.send(f"go nodes {nodes}{restricted}")
        lines = self.until("bestmove")
        best = lines[-1].split()[1]
        iterations = []
        for line in lines:
            tokens = line.split()
            if tokens[:2] != ["info", "depth"] or "score" not in tokens or "pv" not in tokens:
                continue
            if "lowerbound" in tokens or "upperbound" in tokens:
                continue
            score_type, score = tokens[tokens.index("score") + 1:tokens.index("score") + 3]
            pv = tokens[tokens.index("pv") + 1:]
            if not pv:
                continue
            item = {"score": {score_type: int(score) * (1 if board.turn == side else -1)},
                    "move": pv[0], "pv": pv, "depth": int(tokens[2]),
                    "nodes": int(tokens[tokens.index("nodes") + 1])}
            for name in ("tbhits", "tbcutoffs", "lmr_reductions", "lmr_researches",
                         "cut1", "cut2", "cut3", "cut4p", "cut_tt", "fp_prunes",
                         "rfp_try_d1", "rfp_try_d2", "rfp_try_d3", "check_extensions",
                         "qfront_searched"):
                if name in tokens:
                    item[name] = int(tokens[tokens.index(name) + 1])
            iterations.append(item)
        if not iterations:
            raise RuntimeError(f"No exact scored iteration at {board.fen()}: {lines[-6:]}")
        answer = iterations[-1].copy()
        if answer["move"] != best:
            if self.identity.startswith("Chilo"):
                raise RuntimeError(f"Completed PV disagrees with Chilo bestmove at {board.fen()}")
            # Stockfish can terminate during an aspiration retry. Keep the
            # exact score and matching PV of the last completed iteration.
            answer["wire_bestmove"] = best
        if trace:
            answer["iterations"] = iterations
        return answer


def scalar(item):
    score = item["score"]
    if "cp" in score:
        return score["cp"]
    if "mate" in score:
        return 10_000 if score["mate"] > 0 else -10_000
    return 10_000 * score["outcome"]


def exact_table(board, side, tables):
    """Use exact covered outcomes where clock and history allow direct probing."""
    if tables is None or len(board.piece_map()) > 4 or board.castling_rights:
        return None
    # Earlier reversible history can turn an otherwise winning line into a
    # repetition. Zeroing moves reset both that history and the halfmove clock.
    if board.halfmove_clock != 0:
        return None
    try:
        wdl = tables.probe_wdl(board)
    except KeyError:
        return None
    return (1 if wdl == 2 else -1 if wdl == -2 else 0) * (1 if board.turn == side else -1)


def reference_lines(engine, board, row, budget, tables):
    after_move = board.copy()
    after_move.push_uci(row["played"])
    after_reply = after_move.copy()
    after_reply.push_uci(row["reply"])
    result = {}
    for name, root in (("best", board), ("played", after_move), ("reply", after_reply)):
        engine.reset()
        analysis = engine.search(root, budget, row["side"])
        exact = exact_table(root, row["side"], tables)
        if exact is not None:
            analysis["search_score"] = analysis["score"]
            analysis["score"] = {"outcome": exact}
        result[name] = analysis
    return result


def verdict(lines):
    best, played, reply = (scalar(lines[key]) for key in ("best", "played", "reply"))
    if any("outcome" in lines[key]["score"] for key in lines):
        if all("outcome" in lines[key]["score"] for key in lines):
            return "tablebase" if best > reply and best > played and best >= 0 else "other"
        return "mixed"
    if best < -125 or best - played < 100 or best - reply < 100:
        return "other"
    if any("mate" in lines[key]["score"] for key in lines):
        return "mate"
    return "cp"


def inspect_reference(row, args):
    board = restore(row["root"])
    with closing(Engine(args.reference, {"Threads": 1, "Hash": 32})) as engine:
        table_context = chess.syzygy.open_tablebase(str(args.tables)) if args.tables else nullcontext()
        with table_context as tables:
            screen = reference_lines(engine, board, row, args.screen_nodes, tables)
            status = verdict(screen)
            confirm = None
            if status in {"cp", "mate", "tablebase"} or row["source"] == "control":
                confirm = reference_lines(engine, board, row, args.confirm_nodes, tables)
            confirmed = status if confirm and verdict(confirm) == status and status in {
                "cp", "mate", "tablebase"} else None
        return {"screen": screen, "confirm": confirm, "status": confirmed}


def select_cases(rows, results, limit):
    cases = []
    seen_rounds = set()
    seen_positions = set()
    for row in sorted(rows, key=lambda item: (item["game"], item["ply"])):
        if row["source"] == "control" or not results[row["id"]]["status"]:
            continue
        fen_key = " ".join(row["current_fen"].split()[:4])
        if row["round"] in seen_rounds or fen_key in seen_positions:
            continue
        cases.append(row)
        seen_rounds.add(row["round"])
        seen_positions.add(fen_key)
        if len(cases) >= limit:
            break
    return cases


def select_controls(rows, refs, cases, limit):
    eligible = []
    for row in rows:
        if row["source"] != "control":
            continue
        result = refs[row["id"]]
        lines = result["confirm"]
        if (lines and row["played"] == lines["best"]["move"]
                and all("cp" in line["score"] for line in lines.values())
                and abs(scalar(lines["best"]) - scalar(lines["played"])) <= 45):
            eligible.append(row)
    controls = []
    occupied_rounds = {row["round"] for row in cases}
    for case in cases:
        possible = [row for row in eligible if row["round"] not in occupied_rounds]
        if not possible:
            break
        control = min(possible, key=lambda row: (
            abs(row["ply"] - case["ply"]), row["side"] != case["side"], row["id"]))
        occupied_rounds.add(control["round"])
        controls.append(control)
        if len(controls) >= limit:
            break
    return controls


def replay(row, reference, args):
    board = restore(row["root"])
    root = reference["confirm"]["best"]
    budgets = (1,) if row["source"] == "control" else args.scales
    replays = {}
    options = {"Hash": args.hash_mib}
    if args.tables:
        options.update(SyzygyPath=str(args.tables), SyzygyProbeLimit=args.syzygy_limit)
    with closing(Engine(args.chilo, options, args.chilo_arg)) as engine:
        for mode in ("cold", "warm"):
            visits = {}
            for scale in budgets:
                # Chilo's ucinewgame resets draw history. A size change
                # additionally clears TT, killers and history heuristics.
                engine.send(f"setoption name Hash value {24 if args.hash_mib != 24 else 25}")
                engine.send(f"setoption name Hash value {args.hash_mib}")
                engine.reset()
                if mode == "warm":
                    for warm in row["warm"]:
                        engine.search(restore(warm["root"]), warm["nodes"], row["side"])
                visits[str(scale)] = engine.search(board, row["before"]["nodes"] * scale,
                                                   row["side"], trace=True)
            replays[mode] = visits
    with closing(Engine(args.reference, {"Threads": 1, "Hash": 32})) as engine:
        moves = {item["move"] for visits in replays.values() for item in visits.values()}
        scores = {root["move"]: root, row["played"]: reference["confirm"]["played"]}
        for move in sorted(moves - scores.keys()):
            after = board.copy()
            after.push_uci(move)
            engine.reset()
            scores[move] = engine.search(after, args.confirm_nodes, row["side"])
    return {"search": replays, "move_scores": scores}


def run_stage(db, name, rows, worker, workers):
    saved = {key: json.loads(payload) for key, payload in db.execute(
        "SELECT item, payload FROM results WHERE stage = ?", (name,))}
    pending = [row for row in rows if row["id"] not in saved]
    print(f"{name}: {len(rows) - len(pending)}/{len(rows)} cached", flush=True)
    # executor.map returns in input order, making commits and the exported
    # evidence deterministic across worker counts.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for index, (row, result) in enumerate(zip(pending, pool.map(worker, pending)), 1):
            saved[row["id"]] = result
            with db:
                db.execute("INSERT INTO results VALUES (?, ?, ?)",
                           (name, row["id"], json.dumps(result, sort_keys=True)))
            if index % 8 == 0 or index == len(pending):
                print(f"{name}: {len(rows) - len(pending) + index}/{len(rows)}", flush=True)
    return {row["id"]: saved[row["id"]] for row in rows}


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def table_hashes(directory):
    if directory is None:
        return {}
    return {p.name: file_hash(p) for p in sorted(directory.iterdir())
            if p.suffix in {".rtbw", ".rtbz"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("pgn", "reference", "chilo", "output"):
        parser.add_argument(f"--{key}", type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--chilo-name", required=True, help="Exact PGN player name")
    parser.add_argument("--chilo-arg", action="append", default=[], help="Use --chilo-arg=--engine-flag")
    parser.add_argument("--hash-mib", type=int, default=64)
    parser.add_argument("--tables", type=lambda v: Path(v).resolve())
    parser.add_argument("--syzygy-limit", type=int, default=4, choices=range(1, 6))
    parser.add_argument("--scales", nargs="+", type=int, default=[1, 2, 4])
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--primary-only", action="store_true", help="Skip the opponent-rise/small-drop screen")
    parser.add_argument("--screen-nodes", type=int, default=REPLY_BUDGETS[0])
    parser.add_argument("--confirm-nodes", type=int, default=REPLY_BUDGETS[1])
    parser.add_argument("--cases", type=int, default=3)
    parser.add_argument("--controls", type=int, default=0)
    parser.add_argument("--stage", choices=("reference", "all"), default="all")
    args = parser.parse_args()
    if not 0 < args.screen_nodes < args.confirm_nodes or args.cases < 1 or args.controls < 0:
        parser.error("require 0 < screen nodes < confirm nodes, positive cases and nonnegative controls")
    if (args.tables and not args.tables.is_dir()) or not 1 <= args.hash_mib <= 1024:
        parser.error("expected an existing Syzygy directory and Hash in the 1–1024 MiB range")
    if 1 not in args.scales or len(set(args.scales)) != len(args.scales) or min(args.scales) < 1:
        parser.error("scales must be distinct positive integers and include 1")
    if "--weights" in args.chilo_arg:
        weight_index = args.chilo_arg.index("--weights") + 1
        if weight_index >= len(args.chilo_arg):
            parser.error("--chilo-arg=--weights requires another --chilo-arg with the weights path")
        weights = Path(args.chilo_arg[weight_index]).resolve()
        args.chilo_arg[weight_index] = str(weights)
    else:
        weights = args.chilo.with_suffix(".bin")
    contract = {
        "files": {key: file_hash(getattr(args, key)) for key in ("pgn", "reference", "chilo")},
        "tool": file_hash(Path(__file__)),
        "python_chess": chess.__version__,
        "syzygy": table_hashes(args.tables),
        "syzygy_limit": args.syzygy_limit if args.tables else 0,
        "hash_mib": args.hash_mib,
        "chilo_name": args.chilo_name, "chilo_args": args.chilo_arg,
        "weights_sha256": file_hash(weights) if weights.is_file() else None,
        "scales": args.scales, "primary_only": args.primary_only,
        "screen_nodes": args.screen_nodes, "confirm_nodes": args.confirm_nodes,
        "seed": SEED, "cases": args.cases, "controls": args.controls,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    # Exclusive lock covers both database mutation and publication of JSON.
    import fcntl
    with (args.output / ".lock").open("a") as lock, closing(
            sqlite3.connect(args.output / "checkpoint.sqlite3")) as db:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db.execute("CREATE TABLE IF NOT EXISTS contract (payload TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS results (stage TEXT, item TEXT, payload TEXT NOT NULL,"
                   "PRIMARY KEY (stage, item))")
        previous = db.execute("SELECT payload FROM contract").fetchone()
        if previous and json.loads(previous[0]) != contract:
            parser.error("checkpoint contract changed; select a new output directory")
        if not previous:
            with db:
                db.execute("INSERT INTO contract VALUES (?)", (json.dumps(contract),))
        rows = census(args.pgn, args.chilo_name, not args.primary_only)
        refs = run_stage(db, "reference", rows, lambda row: inspect_reference(row, args), args.workers)
        cases = select_cases(rows, refs, args.cases)
        controls = select_controls(rows, refs, cases, args.controls) if args.controls else []
        write_json(args.output / "references.json", {
            "contract": contract, "rows": rows, "results": refs,
            "cases": [row["id"] for row in cases], "controls": [row["id"] for row in controls]})
        print(f"Selected {len(cases)} cases and {len(controls)} controls", flush=True)
        if args.stage == "all":
            measured = run_stage(db, "replay", cases + controls,
                                 lambda row: replay(row, refs[row["id"]], args), args.workers)
            write_json(args.output / "replays.json", measured)


if __name__ == "__main__":
    main()
