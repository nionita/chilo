#!/usr/bin/env python3

import argparse
import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixed_depth_common import (search, option_mapping, sha256, digest, LMR_COUNTERS,
                                SearchError, compare_records)

DEFAULT_POSITIONS = [
    ("startpos", "position startpos"),
    ("middlegame", "position fen r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1"),
    ("tactical", "position fen rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8"),
]

SEARCH_STAT_KEYS = (
    *LMR_COUNTERS,
    "ttprobes",
    "tthits",
    "qttprobes",
    "qtthits",
    "qnodes",
    "qcheck",
    "qnormal",
    "qgen",
    "qsee_skip",
    "qdelta_skip",
    "qsearched",
    "qstandpat_cut",
    "qcut1",
    "qcut2",
    "qcut3",
    "qcut4p",
    "cut1",
    "cut2",
    "cut3",
    "cut4p",
    "cut_tt",
    "cut_cap",
    "cut_killer",
    "cut_quiet",
    "cut_promo",
    "cut_other",
    "null_try",
    "null_cut",
    "null_try_d2",
    "null_cut_d2",
    "null_try_d3",
    "null_cut_d3",
    "null_try_d4p",
    "null_cut_d4p",
)


def parse_position(value):
    if "::" not in value:
        raise argparse.ArgumentTypeError("position must have the form 'name::uci position command'")
    name, command = value.split("::", 1)
    name = name.strip()
    command = command.strip()
    if not name or not command:
        raise argparse.ArgumentTypeError("position name and command must both be non-empty")
    return name, command


def parse_probability(value):
    try:
        probability = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("probability must be a number") from exc
    if probability < 0.0 or probability > 1.0:
        raise argparse.ArgumentTypeError("probability must be between 0 and 1")
    return probability


def strip_inline_comment(line):
    return line.split("#", 1)[0].strip()


def fen_position_name(line_number):
    return f"fen_{line_number:06d}"


def load_fen_positions(path, offset, max_positions, sample_rate, seed):
    rng = random.Random(seed)
    positions = []
    valid_rows = 0
    source = Path(path)
    with source.open() as handle:
        for line_number, line in enumerate(handle, start=1):
            fen = strip_inline_comment(line)
            if not fen:
                continue
            valid_rows += 1
            if valid_rows <= offset:
                continue
            if sample_rate < 1.0 and rng.random() > sample_rate:
                continue
            if len(fen.split()) < 6:
                raise ValueError(f"{source}:{line_number}: expected a full FEN with at least 6 fields")
            positions.append(
                {
                    "name": fen_position_name(line_number),
                    "cmd": f"position fen {fen}",
                    "fen": fen,
                    "source": str(source),
                    "line_number": line_number,
                }
            )
            if max_positions and len(positions) >= max_positions:
                break
    if not positions:
        raise ValueError(f"no FEN positions selected from {source}")
    return positions


def build_engine_argv(binary, weights):
    argv = [str(binary)]
    if weights:
        argv.extend(["--weights", str(weights)])
    return argv


def run_once(engine_argv, position_cmd, depth, options=None, timeout=60):
    return search(engine_argv, position_cmd, depth, options, timeout)


def summarize_variant(runs):
    median_engine_ms = statistics.median(run["engine_ms"] for run in runs)
    median_wall_ms = statistics.median(run["wall_ms"] for run in runs)
    median_nodes = statistics.median(run["nodes"] for run in runs)
    summary = {
        "runs": runs,
        "median_engine_ms": median_engine_ms,
        "median_wall_ms": round(median_wall_ms, 3),
        "median_nps": statistics.median(run["nps"] for run in runs),
        "nodes": median_nodes,
    }
    for key in SEARCH_STAT_KEYS:
        values = [run[key] for run in runs if key in run]
        if len(values) == len(runs):
            summary[key] = statistics.median(values)
    return summary


def pct_delta(candidate, baseline):
    if baseline == 0:
        return None
    return round((candidate - baseline) * 100.0 / baseline, 2)


def summarize_totals(positions):
    totals = {"baseline": {}, "candidate": {}}
    for variant_name in ("baseline", "candidate"):
        variant_summaries = [position["variants"][variant_name] for position in positions]
        total_nodes = sum(variant["nodes"] for variant in variant_summaries)
        total_engine_ms = sum(variant["median_engine_ms"] for variant in variant_summaries)
        total_wall_ms = sum(variant["median_wall_ms"] for variant in variant_summaries)
        totals[variant_name] = {
            "total_nodes": total_nodes,
            "total_engine_ms": total_engine_ms,
            "total_wall_ms": round(total_wall_ms, 3),
            "median_engine_ms_per_position": statistics.median(
                variant["median_engine_ms"] for variant in variant_summaries
            ),
            "weighted_nps": int(total_nodes * 1000 / total_engine_ms) if total_engine_ms > 0 else 0,
        }
        for key in SEARCH_STAT_KEYS:
            if all(key in variant for variant in variant_summaries):
                totals[variant_name][f"total_{key}"] = sum(variant[key] for variant in variant_summaries)

    base = totals["baseline"]
    cand = totals["candidate"]
    totals["delta"] = {
        "total_nodes_pct": pct_delta(cand["total_nodes"], base["total_nodes"]),
        "total_engine_ms_pct": pct_delta(cand["total_engine_ms"], base["total_engine_ms"]),
        "total_wall_ms_pct": pct_delta(cand["total_wall_ms"], base["total_wall_ms"]),
        "weighted_nps_pct": pct_delta(cand["weighted_nps"], base["weighted_nps"]),
    }
    for key in SEARCH_STAT_KEYS:
        total_key = f"total_{key}"
        if total_key in base and total_key in cand:
            totals["delta"][f"{key}_pct"] = pct_delta(cand[total_key], base[total_key])
    return totals


def format_search_stats(values):
    if "qnodes" not in values:
        return " ".join(f"{key}={values[key]}" for key in LMR_COUNTERS if key in values)
    cut_values = [values.get(key, 0) for key in ("cut1", "cut2", "cut3", "cut4p")]
    cut_total = sum(cut_values)
    cut1_pct = round(cut_values[0] * 100.0 / cut_total, 2) if cut_total else 0.0
    qnode_pct = round(values["qnodes"] * 100.0 / values["nodes"], 2) if values["nodes"] else 0.0
    lmr_text = " ".join(f"{key}={format_number(values[key])}" for key in LMR_COUNTERS if key in values)
    parts = [lmr_text,
        f" qnodes={format_number(values['qnodes'])} qnodes_pct={qnode_pct}% "
        f"cuts={format_number(cut_total)} cut1={format_number(cut_values[0])} "
        f"cut2={format_number(cut_values[1])} cut3={format_number(cut_values[2])} "
        f"cut4p={format_number(cut_values[3])} cut1_pct={cut1_pct}%"
    ]
    if "ttprobes" in values:
        parts.append(" " + " ".join(
            f"{key}={format_number(values[key])}"
            for key in ("ttprobes", "tthits", "qttprobes", "qtthits") if key in values
        ))
    if "qcheck" in values:
        qcheck_pct = round(values["qcheck"] * 100.0 / values["qnodes"], 2) if values["qnodes"] else 0.0
        qsearched_pct = round(values.get("qsearched", 0) * 100.0 / values["qgen"], 2) if values.get("qgen", 0) else 0.0
        qcut_values = [values.get(key, 0) for key in ("qcut1", "qcut2", "qcut3", "qcut4p")]
        qcut_total = sum(qcut_values)
        qcut1_pct = round(qcut_values[0] * 100.0 / qcut_total, 2) if qcut_total else 0.0
        parts.append(
            f" qcheck={format_number(values['qcheck'])} qcheck_pct={qcheck_pct}% "
            f"qnormal={format_number(values.get('qnormal', 0))} qgen={format_number(values.get('qgen', 0))} "
            f"qsearched={format_number(values.get('qsearched', 0))} qsearched_pct={qsearched_pct}% "
            f"qsee_skip={format_number(values.get('qsee_skip', 0))} "
            f"qdelta_skip={format_number(values.get('qdelta_skip', 0))} "
            f"qstandpat_cut={format_number(values.get('qstandpat_cut', 0))} "
            f"qcuts={format_number(qcut_total)} qcut1={format_number(qcut_values[0])} "
            f"qcut2={format_number(qcut_values[1])} qcut3={format_number(qcut_values[2])} "
            f"qcut4p={format_number(qcut_values[3])} qcut1_pct={qcut1_pct}%"
        )
    if "cut_tt" in values:
        parts.append(
            f" cut_tt={format_number(values.get('cut_tt', 0))} "
            f"cut_cap={format_number(values.get('cut_cap', 0))} "
            f"cut_killer={format_number(values.get('cut_killer', 0))} "
            f"cut_quiet={format_number(values.get('cut_quiet', 0))} "
            f"cut_promo={format_number(values.get('cut_promo', 0))} "
            f"cut_other={format_number(values.get('cut_other', 0))}"
        )
    if "null_try" in values:
        null_cut_pct = round(values.get("null_cut", 0) * 100.0 / values["null_try"], 2) if values["null_try"] else 0.0
        null_cut_d2_pct = (
            round(values.get("null_cut_d2", 0) * 100.0 / values["null_try_d2"], 2)
            if values.get("null_try_d2", 0)
            else 0.0
        )
        null_cut_d3_pct = (
            round(values.get("null_cut_d3", 0) * 100.0 / values["null_try_d3"], 2)
            if values.get("null_try_d3", 0)
            else 0.0
        )
        null_cut_d4p_pct = (
            round(values.get("null_cut_d4p", 0) * 100.0 / values["null_try_d4p"], 2)
            if values.get("null_try_d4p", 0)
            else 0.0
        )
        parts.append(
            f" null_try={format_number(values['null_try'])} "
            f"null_cut={format_number(values.get('null_cut', 0))} "
            f"null_cut_pct={null_cut_pct}% "
            f"null_try_d2={format_number(values.get('null_try_d2', 0))} "
            f"null_cut_d2={format_number(values.get('null_cut_d2', 0))} "
            f"null_cut_d2_pct={null_cut_d2_pct}% "
            f"null_try_d3={format_number(values.get('null_try_d3', 0))} "
            f"null_cut_d3={format_number(values.get('null_cut_d3', 0))} "
            f"null_cut_d3_pct={null_cut_d3_pct}% "
            f"null_try_d4p={format_number(values.get('null_try_d4p', 0))} "
            f"null_cut_d4p={format_number(values.get('null_cut_d4p', 0))} "
            f"null_cut_d4p_pct={null_cut_d4p_pct}%"
        )
    return "".join(parts)


def format_number(value):
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def format_duration(seconds):
    seconds = max(0, int(round(seconds)))
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def progress_interval(position_count):
    if position_count <= 0:
        return 1
    return max(1, position_count // 50)


def main():
    parser = argparse.ArgumentParser(description="Compare two UCI binaries at a fixed search depth.")
    parser.add_argument("--baseline", required=True, help="Path to the baseline UCI binary")
    parser.add_argument("--candidate", required=True, help="Path to the candidate UCI binary")
    parser.add_argument("--baseline-option", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--candidate-option", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--timeout", type=float, default=60, help="Per-search watchdog seconds")
    parser.add_argument("--depth", type=int, default=6, help="Fixed search depth")
    parser.add_argument("--runs", type=int, default=5, help="Measured runs per position and binary")
    parser.add_argument("--warmups", type=int, default=1, help="Warm-up runs per position and binary")
    parser.add_argument("--fen-file", help="Optional file with one FEN per non-empty line")
    parser.add_argument("--max-positions", type=int, default=0, help="Maximum selected FEN positions; 0 means unlimited")
    parser.add_argument("--offset", type=int, default=0, help="Skip this many valid FEN rows before selecting")
    parser.add_argument("--sample-rate", type=parse_probability, default=1.0, help="Randomly keep FEN rows with probability P")
    parser.add_argument("--seed", type=int, default=1, help="Random seed for --sample-rate")
    parser.add_argument("--weights", help="NNUE weights file to pass to both engines")
    parser.add_argument("--baseline-weights", help="NNUE weights file to pass only to the baseline engine")
    parser.add_argument("--candidate-weights", help="NNUE weights file to pass only to the candidate engine")
    parser.add_argument(
        "--position",
        action="append",
        default=[],
        type=parse_position,
        help="Benchmark position as 'name::uci position command'; can be repeated",
    )
    parser.add_argument("--output-dir", help="Optional directory for JSON and text summaries")
    parser.add_argument("--no-progress", action="store_true", help="Do not print progress updates to stderr")
    args = parser.parse_args()
    if args.depth <= 0:
        parser.error("--depth must be positive")
    if args.runs <= 0:
        parser.error("--runs must be positive")
    if args.warmups < 0:
        parser.error("--warmups must be non-negative")
    if args.max_positions < 0:
        parser.error("--max-positions must be non-negative")
    if args.offset < 0:
        parser.error("--offset must be non-negative")

    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        variant_options = {name: option_mapping(getattr(args, name + '_option'))
                           for name in ('baseline', 'candidate')}
    except ValueError as error:
        parser.error(str(error))
    baseline = Path(args.baseline).resolve()
    candidate = Path(args.candidate).resolve()
    baseline_weights = args.baseline_weights or args.weights
    candidate_weights = args.candidate_weights or args.weights

    positions = []
    if args.fen_file:
        positions.extend(
            load_fen_positions(args.fen_file, args.offset, args.max_positions, args.sample_rate, args.seed)
        )
    if args.position:
        positions.extend({"name": name, "cmd": cmd} for name, cmd in args.position)
    if not positions:
        positions = [{"name": name, "cmd": cmd} for name, cmd in DEFAULT_POSITIONS]

    results = {
        "depth": args.depth,
        "runs": args.runs,
        "warmups": args.warmups,
        "fen_file": args.fen_file,
        "max_positions": args.max_positions,
        "offset": args.offset,
        "sample_rate": args.sample_rate,
        "seed": args.seed,
        "baseline": str(baseline),
        "candidate": str(candidate),
        "baseline_weights": str(baseline_weights) if baseline_weights else None,
        "candidate_weights": str(candidate_weights) if candidate_weights else None,
        "positions": [],
    }

    engine_argvs = {
        "baseline": build_engine_argv(baseline, baseline_weights),
        "candidate": build_engine_argv(candidate, candidate_weights),
    }

    results['options'] = variant_options
    results['timeout'] = args.timeout
    results['runner_sha256'] = digest([sha256(Path(__file__)), sha256(Path(__file__).with_name('fixed_depth_common.py'))])
    results['ordered_positions_sha256'] = digest([p['cmd'] for p in positions])
    results['selected_positions'] = positions
    results['artifacts'] = {}
    for name, binary, net in [('baseline', baseline, baseline_weights), ('candidate', candidate, candidate_weights)]:
        effective_net = Path(net).resolve() if net else binary.with_suffix('.bin')
        if net and not effective_net.is_file():
            raise ValueError(f'missing explicit network: {effective_net}')
        results['artifacts'][name] = {'engine': str(binary), 'engine_sha256': sha256(binary),
            'weights_path': str(effective_net),
            'weights': str(effective_net) if effective_net.exists() else 'built-in',
            'weights_sha256': sha256(effective_net) if effective_net.exists() else None}
    if args.output_dir and Path(args.output_dir).exists():
        parser.error('output directory already exists')
    if args.output_dir:
        Path(args.output_dir).mkdir(parents=True)
        (Path(args.output_dir) / 'contract.json').write_text(json.dumps(results, indent=2) + '\n')
    def check_artifact(name):
        identity = results['artifacts'][name]
        net = Path(identity['weights_path'])
        changed_net = (sha256(net) if net.is_file() else None) != identity['weights_sha256']
        if sha256(identity['engine']) != identity['engine_sha256'] or changed_net:
            raise SearchError('artifact changed during benchmark', {'artifacts': identity})

    def measure(name, position):
        try:
            check_artifact(name)
            result = run_once(engine_argvs[name], position['cmd'], args.depth, variant_options[name], args.timeout)
            check_artifact(name)
            return result
        except SearchError as error:
            if args.output_dir:
                (Path(args.output_dir) / 'failure.json').write_text(json.dumps(error.evidence, indent=2) + '\n')
            raise

    total_positions = len(positions)
    report_every = progress_interval(total_positions)
    progress_start = time.perf_counter()
    if not args.no_progress:
        runs_per_position = 2 * (args.warmups + args.runs)
        print(
            f"progress: 0/{total_positions} positions complete, "
            f"{runs_per_position} engine runs per position",
            file=sys.stderr,
            flush=True,
        )

    for position_index, position in enumerate(positions, start=1):
        position_result = {**position, "variants": {}}

        for variant_name in ("baseline", "candidate"):
            for _ in range(args.warmups):
                measure(variant_name, position)
            measured_runs = [
                measure(variant_name, position)
                for _ in range(args.runs)
            ]
            position_result["variants"][variant_name] = summarize_variant(measured_runs)

        base = position_result["variants"]["baseline"]
        cand = position_result["variants"]["candidate"]
        position_result["delta"] = {
            "nodes_pct": pct_delta(cand["nodes"], base["nodes"]),
            "engine_ms_pct": pct_delta(cand["median_engine_ms"], base["median_engine_ms"]),
            "wall_ms_pct": pct_delta(cand["median_wall_ms"], base["median_wall_ms"]),
            "nps_pct": pct_delta(cand["median_nps"], base["median_nps"]),
        }
        results["positions"].append(position_result)
        if args.output_dir:
            with (Path(args.output_dir) / 'positions.jsonl').open('a') as journal:
                journal.write(json.dumps(position_result) + '\n')

        if not args.no_progress and (
            position_index == 1 or position_index == total_positions or position_index % report_every == 0
        ):
            elapsed = time.perf_counter() - progress_start
            remaining = total_positions - position_index
            eta = (elapsed / position_index) * remaining if position_index > 0 else 0
            print(
                f"progress: {position_index}/{total_positions} positions complete "
                f"({remaining} left), elapsed {format_duration(elapsed)}, "
                f"eta {format_duration(eta)}, last={position['name']}",
                file=sys.stderr,
                flush=True,
            )

    results["aggregate"] = summarize_totals(results["positions"])
    results['comparison'] = compare_records(
        [{**p['variants']['baseline']['runs'][0], 'nodes': p['variants']['baseline']['nodes']} for p in results['positions']],
        [{**p['variants']['candidate']['runs'][0], 'nodes': p['variants']['candidate']['nodes']} for p in results['positions']])

    lines = []
    lines.append(
        f"Fixed-depth search benchmark: depth {args.depth}, {args.runs} measured runs after {args.warmups} warm-up run(s)"
    )
    lines.append(f"Positions: {len(results['positions'])}")
    if args.fen_file:
        lines.append(
            f"FEN file: {args.fen_file} offset={args.offset} max_positions={args.max_positions} "
            f"sample_rate={args.sample_rate} seed={args.seed}"
        )
    if baseline_weights or candidate_weights:
        lines.append(f"weights: baseline={baseline_weights or '(sidecar/builtin)'} candidate={candidate_weights or '(sidecar/builtin)'}")
    lines.append("")
    for position in results["positions"]:
        lines.append(f"[{position['name']}]")
        for variant_name in ("baseline", "candidate"):
            variant = position["variants"][variant_name]
            lines.append(
                f"  {variant_name}: nodes={format_number(variant['nodes'])} "
                f"median_engine_ms={format_number(variant['median_engine_ms'])} "
                f"median_wall_ms={variant['median_wall_ms']:.3f} median_nps={format_number(variant['median_nps'])} "
                f"bestmove={variant['runs'][0]['bestmove']}"
                f"{format_search_stats(variant)}"
            )
        delta = position["delta"]
        lines.append(
            f"  delta candidate-vs-baseline: nodes={delta['nodes_pct']}% engine_ms={delta['engine_ms_pct']}% "
            f"wall_ms={delta['wall_ms_pct']}% nps={delta['nps_pct']}%"
        )
        lines.append("")

    aggregate = results["aggregate"]
    lines.append("[aggregate]")
    for variant_name in ("baseline", "candidate"):
        variant = aggregate[variant_name]
        lines.append(
            f"  {variant_name}: total_nodes={format_number(variant['total_nodes'])} "
            f"total_engine_ms={format_number(variant['total_engine_ms'])} "
            f"median_engine_ms_per_position={format_number(variant['median_engine_ms_per_position'])} "
            f"weighted_nps={variant['weighted_nps']}"
            f"{format_search_stats({'nodes': variant['total_nodes'], **{key: variant[f'total_{key}'] for key in SEARCH_STAT_KEYS if f'total_{key}' in variant}})}"
        )
    delta = aggregate["delta"]
    lines.append(
        f"  delta candidate-vs-baseline: total_nodes={delta['total_nodes_pct']}% "
        f"total_engine_ms={delta['total_engine_ms_pct']}% weighted_nps={delta['weighted_nps_pct']}%"
    )

    lines.append(f"  score_changes={results['comparison']['score_changes']} "
                 f"bestmove_changes={results['comparison']['bestmove_changes']} "
                 f"total_nodes_ratio={results['comparison']['total_nodes_ratio']}")
    lines.append("  largest node increases: " + json.dumps(results['comparison']['largest_node_increases']))
    summary = "\n".join(lines)
    print(summary)

    if args.output_dir:
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "benchmark_fixed_depth.json").write_text(json.dumps(results, indent=2))
        (output_dir / "benchmark_fixed_depth.txt").write_text(summary)


if __name__ == "__main__":
    try:
        main()
    except SearchError as error:
        print(json.dumps(error.evidence, indent=2), file=sys.stderr)
        raise SystemExit(1)
