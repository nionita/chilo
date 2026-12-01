#!/usr/bin/env python3
"""Trace the actual Barbarossa reply in parity-checked Chilo replays."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

from analyze_gameplay import file_hash, restore, table_hashes, write_json


def uci_position(root):
    moves = " moves " + " ".join(root["moves"]) if root["moves"] else ""
    return "position fen " + root["fen"] + moves


def run_visit(trace_binary, tables, row, mode, full_depth=False, prefix=None, reply=None, *,
              scale=1, movetime=None, pilot_line=None, intervention=None, site=None, cli=(), hash_mib=64, syzygy_limit=4, fixed_depth=None):
    target = restore(row["root"])
    prefix = [row["played"]] if prefix is None else prefix
    for move in prefix:
        target.push_uci(move)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CHILO_TRACE_REPLY_", "CHILO_PILOT_"))}
    env["CHILO_TRACE_REPLY_FEN"] = target.fen(en_passant="fen")
    env["CHILO_TRACE_REPLY_MOVE"] = reply or row["reply"]
    env["CHILO_TRACE_REPLY_PLY"] = str(len(prefix))
    if full_depth:
        env["CHILO_TRACE_REPLY_FULL_DEPTH"] = "1"
    if pilot_line is not None:
        board = restore(row["root"])
        env["CHILO_PILOT_ROOT"] = board.fen(en_passant="fen")
        targets = []
        for ply, move in enumerate(pilot_line):
            if ply:
                targets.append(f"{ply} {move} {board.fen(en_passant='fen')}")
            board.push_uci(move)
        env["CHILO_PILOT_LINE"] = "\n".join(targets)
        if intervention:
            env["CHILO_PILOT_INTERVENTION"] = intervention
        if site:
            for field in ("site", "iteration", "depth"):
                env[f"CHILO_PILOT_{field.upper()}"] = str(site[field])
        if movetime is not None:
            env["CHILO_PILOT_SILENT"] = "1"
    commands = ["uci", f"setoption name Hash value {hash_mib}"]
    if tables:
        commands += [f"setoption name SyzygyProbeLimit value {syzygy_limit}",
                     f"setoption name SyzygyPath value {tables}"]
    commands += ["ucinewgame", "isready"]
    if mode == "warm":
        for warm in row["warm"]:
            commands.extend((uci_position(warm["root"]), f"go nodes {warm['nodes']}"))
    go = f"nodes {row['before']['nodes'] * scale}"
    if fixed_depth is not None:
        go = f"depth {fixed_depth}"
    elif movetime is not None:
        go = f"movetime {movetime}"
    commands.extend((uci_position(row["root"]), f"go {go}", "quit"))
    process = subprocess.run([str(trace_binary), "--sync-search", *cli], env=env,
                             input="\n".join(commands) + "\n", capture_output=True,
                             text=True, timeout=180, check=True)
    lines = process.stdout.splitlines()
    bestmoves = [i for i, line in enumerate(lines) if line.startswith("bestmove ")]
    expected_searches = 1 + (len(row["warm"]) if mode == "warm" else 0)
    if len(bestmoves) != expected_searches:
        raise ValueError(f"{row['id']} {mode}: failed to complete {expected_searches} searches")
    start = bestmoves[-2] + 1 if len(bestmoves) > 1 else 0
    result = []
    elapsed = 0
    for line in lines[start:bestmoves[-1]]:
        if not line.startswith("info depth ") or " pv " not in line:
            continue
        tokens = line.split()
        kind, score = tokens[tokens.index("score") + 1:tokens.index("score") + 3]
        elapsed = int(tokens[tokens.index("time") + 1])
        result.append({
            "depth": int(tokens[2]),
            "score": {kind: int(score)},
            "nodes": int(tokens[tokens.index("nodes") + 1]),
            "pv": tokens[tokens.index("pv") + 1:],
        })
    if not result or result[-1]["pv"][0] != lines[bestmoves[-1]].split()[1]:
        raise ValueError(f"{row['id']} {mode}: trace search has no complete matching PV")
    events = []
    stronger = None
    for line in process.stderr.splitlines():
        if line.startswith("reply_trace "):
            _, iteration, depth, pv, alpha, beta, event, first, second, third, *site = line.split()
            item = {
                "iteration": int(iteration), "depth": int(depth), "pv": bool(int(pv)),
                "alpha": int(alpha), "beta": int(beta), "event": event,
                "values": [int(first), int(second), int(third)],
            }
            if site:
                item["site"] = int(site[0])
            events.append(item)
        elif line.startswith("pilot_stronger "):
            stronger = list(map(int, line.split()[1:]))
    return {"iterations": result, "events": events, "completed_ms": elapsed,
            "first_stronger": stronger}


def reduced_final_visit(trace):
    iteration = trace["iterations"][-1]["depth"]
    final = [event for event in trace["events"] if event["iteration"] == iteration]
    return any(row["event"] == "search" and row["values"][1] < row["values"][2] for row in final)


def trace_case(row, replay, args):
    result = {}
    settings = args.settings
    options = {"cli": settings["chilo_args"], "hash_mib": settings["hash_mib"],
               "syzygy_limit": settings["syzygy_limit"]}
    for mode in ("cold", "warm"):
        baseline = run_visit(args.trace_binary, args.tables, row, mode, **options)
        expected = replay["search"][mode]["1"]["iterations"]
        fields = ("depth", "score", "nodes", "pv")
        if baseline["iterations"] != [{key: item[key] for key in fields} for item in expected]:
            raise ValueError(f"{row['id']} {mode}: trace build disagrees with frozen binary")
        entry = {"baseline": baseline}
        if row["source"] != "control" and reduced_final_visit(baseline):
            entry["full_depth_reply"] = run_visit(args.trace_binary, args.tables, row, mode,
                                                  full_depth=True, **options)
        result[mode] = entry
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("trace-binary", "input"):
        parser.add_argument(f"--{name}", required=True, type=lambda value: Path(value).resolve())
    parser.add_argument("--tables", type=lambda value: Path(value).resolve())
    parser.add_argument("--case", action="append", help="Trace only this selected ID; repeat for multiple IDs")
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 9))
    args = parser.parse_args()
    refs = json.loads((args.input / "references.json").read_text())
    args.settings = refs["contract"]
    if table_hashes(args.tables) != args.settings["syzygy"]:
        parser.error("pass the same hashed tablebase set as the reference/replay run")
    replays_file = args.input / "replays.json"
    replays = json.loads(replays_file.read_text())
    rows = {row["id"]: row for row in refs["rows"]}
    selected = refs["cases"] + refs["controls"]
    if args.case:
        if any(key not in selected for key in args.case):
            parser.error("--case must identify a selected and replayed case")
        selected = args.case
    results = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = pool.map(lambda key: trace_case(rows[key], replays[key], args), selected)
        for count, (key, result) in enumerate(zip(selected, jobs), 1):
            results[key] = result
            if count % 8 == 0 or count == len(selected):
                print(f"trace: {count}/{len(selected)}", flush=True)
    write_json(args.input / "reply-traces.json", {
        "trace_binary_sha256": file_hash(args.trace_binary), "replays_sha256": file_hash(replays_file),
        "tool_sha256": file_hash(Path(__file__)), "results": results,
    })


if __name__ == "__main__":
    main()
