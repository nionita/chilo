"""Short real-process match tests; no production net or third-party Python needed."""
import copy
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(os.environ.get("CHILO_SELFPLAY_BIN", ROOT / "build/release/selfplay_collect"))
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def zero_net(path):
    manifest = json.loads((ROOT / "generated/generated_nnue_manifest.json").read_text())
    header = struct.pack("<8s10I64s64s", b"CHNNUEB5", 32, 8, 255, 32, 4, 8, 127, 2, 13, 64,
                         manifest["contract_id"].encode(), manifest["contract_sha256"].encode())
    path.write_bytes(header + bytes(13*64*32*2 + 32*2 + 8*64 + 8*4 + 8 + 4))


class Matches(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        zero_net(self.root / "net.bin")
        (self.root / "openings.fen").write_text(START + "\n" +
            "7k/8/5K2/8/8/8/P7/8 b - - 0 1\n")
        self.config = {
            "schema": "chilo.selfplay_match.v1", "weights": "net.bin",
            "players": [{"name": name, "parameters": {"futility_margins": [120, 240, 360]}}
                        for name in ("a", "b")],
            "openings": {"file": "openings.fen", "order": "sequential", "seed": 1},
            "budget": {"mode": "fixed_nodes_per_move", "nodes": 300}, "max_pairs": 2,
            "adjudication": {"maxmoves": 3, "resign": {"movecount": 0}, "draw": {"movecount": 0}}}
        self.save()

    def save(self):
        (self.root / "config.json").write_text(json.dumps(self.config))

    def command(self, name="run", resume=False):
        return [str(BIN), "--match-config", str(self.root / "config.json"), "--run-dir", str(self.root / name)] + (["--resume"] if resume else [])

    def run_match(self, name="run", resume=False, good=True):
        result = subprocess.run(self.command(name, resume), capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode == 0, good, result.stdout + result.stderr)
        return result

    def games(self, name="run"):
        return [json.loads(line)["game"] for line in (self.root / name / "games.jsonl").read_text().splitlines()]

    def test_rule50_damping_contract(self):
        self.config['players'][0]['parameters']['rule50_eval_damping'] = True
        self.save()
        self.run_match()
        self.run_match(resume=True)
        self.config['players'][0]['parameters']['rule50_eval_damping'] = False
        self.save()
        self.assertIn('contract mismatch', self.run_match(resume=True, good=False).stderr)
        self.config['players'][0]['parameters']['rule50_eval_damping'] = 'true'
        self.save()
        self.assertIn('must be boolean', self.run_match('invalid', good=False).stderr)

    def test_pairs_and_terminal_resume(self):
        self.run_match()
        games = self.games()
        self.assertEqual([g["white_player"] for g in games], [0, 1, 0, 1])
        self.assertEqual([g["pair"] for g in games], [0, 0, 1, 1])
        for a, b in zip(games[::2], games[1::2]):
            self.assertEqual(a["a_score"] + b["a_score"], 2)
            self.assertEqual([m["uci"] for m in a["moves"]], [m["uci"] for m in b["moves"]])
            self.assertTrue(all(m["nodes"] <= 300 for m in a["moves"]))
        before = (self.root / "run/games.jsonl").read_bytes()
        self.run_match(resume=True)
        self.assertEqual(before, (self.root / "run/games.jsonl").read_bytes())
        self.run_match(good=False)

    def test_between_games_and_torn_tail_resume(self):
        self.run_match()
        expected = self.games()
        path = self.root / "run/games.jsonl"
        first = path.read_bytes().splitlines(keepends=True)[0]
        path.write_bytes(first + b'{"game":')
        self.run_match(resume=True)
        actual = self.games()
        for records in (expected, actual):
            for g in records:
                g.pop("elapsed_ms")
                for m in g["moves"]: m.pop("elapsed_ms")
        self.assertEqual(expected, actual)

    def test_corrupt_committed_record_rejected(self):
        self.run_match()
        path = self.root / "run/games.jsonl"
        text = path.read_text().replace('"a_score":1', '"a_score":0', 1)
        path.write_text(text)
        self.assertIn("checksum mismatch", self.run_match(resume=True, good=False).stderr)

    def test_changed_contract_rejected(self):
        self.run_match()
        self.config["players"][0]["parameters"]["futility_margins"] = [0, 0, 50, 100]
        self.save()
        self.assertIn("contract mismatch", self.run_match(resume=True, good=False).stderr)

    def test_partial_root_result_contract_and_completed_scores(self):
        self.config["max_pairs"] = 1
        first, second = [player["parameters"] for player in self.config["players"]]
        first["partial_root_result"] = True
        self.save()
        self.run_match()
        for game in self.games():
            for move in game["moves"]:
                if move["player"] == 0:
                    self.assertGreater(move["completed_depth"], 0)
                    self.assertIsInstance(move["completed_score"], int)
                    self.assertEqual(move["depth"], move["completed_depth"] + move["score_is_lower_bound"])
                    if not move["score_is_lower_bound"]:
                        self.assertEqual(move["score"], move["completed_score"])
                else:
                    self.assertNotIn("score_is_lower_bound", move)
        second["partial_root_result"] = False
        self.save()
        self.run_match(resume=True)
        first["partial_root_result"] = False
        self.save()
        self.assertIn("contract mismatch", self.run_match(resume=True, good=False).stderr)
        first["partial_root_result"] = "true"
        self.save()
        self.assertIn("partial_root_result must be boolean", self.run_match("invalid", good=False).stderr)

        first["partial_root_result"] = True
        self.config["budget"]["nodes"] = 1
        self.save()
        self.run_match("no-completed-iteration")
        for game in self.games("no-completed-iteration"):
            for move in game["moves"]:
                if move["player"] == 0:
                    self.assertEqual(move["completed_depth"], 0)
                    self.assertIsNone(move["completed_score"])

    def test_lmr_depth_scaling_contract(self):
        params = self.config["players"][0]["parameters"]
        setting = {"coefficient": 0.40, "anchor": 5}
        for invalid in ({"coefficient": True, "anchor": 5}, {"coefficient": 0.40, "anchor": 0},
                        {"coefficient": -0.40, "anchor": 5}, {"coefficient": 0.40}):
            params["lmr_depth_scaling"] = invalid
            self.save()
            self.assertIn("lmr_depth_scaling", self.run_match("invalid", good=False).stderr)

        params["lmr_depth_scaling"] = setting
        self.save()
        self.run_match()
        manifest = json.loads((self.root / "run/manifest.json").read_text())
        self.assertEqual([p["parameters"]["lmr_depth_scaling"]
                          for p in manifest["contract"]["settings"]["players"]],
                         [setting, {"coefficient": 0.0, "anchor": 8.0}])
        self.assertTrue(all(m["lmr_depth_scaled_scouts"] == 0 for g in self.games() for m in g["moves"]))
        self.run_match(resume=True)
        for key, changed in (("anchor", 6), ("coefficient", 0.0)):
            params["lmr_depth_scaling"] = setting | {key: changed}
            self.save()
            self.assertIn("contract mismatch", self.run_match(resume=True, good=False).stderr)

    def test_pv_before_implicit_and_explicit_configs_share_resume_contract(self):
        self.config["budget"]["nodes"] = 12000
        for player in self.config["players"]:
            player["parameters"]["futility_margins"] = []
        self.save()
        self.run_match()
        reductions = [0, 0]
        for game in self.games():
            for move in game["moves"]:
                reductions[move["player"]] += move["lmr_reductions"]
                self.assertLessEqual(move["lmr_researches"], move["lmr_reductions"])
                self.assertLessEqual(move["lmr_pv_researches"], move["lmr_pv_reductions"])
        self.assertGreater(reductions[0], 0)
        self.assertGreater(reductions[1], 0)
        journal = self.root / "run/games.jsonl"
        before = journal.read_bytes()
        first = self.config["players"][0]["parameters"]
        first.update(lmr_scheme="log_quiet", lmr_pv_policy="subtract_one_before_clip")
        self.save()
        self.run_match(resume=True)
        self.assertEqual(before, journal.read_bytes())
        first["lmr_pv_policy"] = "exclude"
        self.save()
        self.assertIn("lmr_pv_policy", self.run_match(resume=True, good=False).stderr)
        self.assertEqual(before, journal.read_bytes())

    def test_fixed_lmr_policy_and_per_player_checking_settings(self):
        first = self.config['players'][0]['parameters']
        first.update(lmr_scheme='log_quiet', lmr_passed_pawn_policy='exclude_all',
                     lmr_pv_policy='subtract_one_before_clip', qs_frontier_checks=False,
                     check_extension_policy='nonnegative_see')
        self.save()
        self.run_match()
        manifest = json.loads((self.root / 'run/manifest.json').read_text())
        players = manifest['contract']['settings']['players']
        for player in players:
            self.assertEqual(player['parameters']['lmr_scheme'], 'log_quiet')
            self.assertEqual(player['parameters']['lmr_pv_policy'], 'subtract_one_before_clip')
            self.assertEqual(player['parameters']['check_extension_policy'], 'nonnegative_see')
        self.assertFalse(players[0]['parameters']['qs_frontier_checks'])
        self.assertTrue(players[1]['parameters']['qs_frontier_checks'])
        self.run_match(resume=True)
        for field, retired in (('lmr_pv_policy', 'subtract_one_after_clip'), ('lmr_pv_policy', None),
                               ('lmr_pv_policy', 'invalid'), ('lmr_passed_pawn_policy', 'exclude_rank_6_7'),
                               ('qs_promotion_policy', 'queen_only'), ('qs_frontier_checks', 1),
                               ('check_extension_policy', 'off'), ('check_extensions', False)):
            with self.subTest(field=field, value=retired):
                first[field] = retired
                self.save()
                self.assertIn(field, self.run_match(good=False).stderr)
                del first[field]

    def test_lmr_validation(self):
        for value in ("legacy", "unknown", "", 1, True, None, []):
            with self.subTest(value=value):
                self.config["players"][0]["parameters"]["lmr_scheme"] = value
                self.save()
                self.assertIn("lmr_scheme", self.run_match(good=False).stderr)

    def test_rfp_per_player_and_resume_contract(self):
        # A zero evaluator can exercise eligibility but never clears the 150*d
        # margin. Supply a constant non-mate evaluation to exercise cutoffs too.
        net = self.root / "net.bin"
        net.write_bytes(net.read_bytes()[:-4] + struct.pack("<i", 8000))
        self.config["players"][0]["parameters"]["reverse_futility_enabled"] = True
        self.config["budget"]["nodes"] = 5000
        self.save()
        self.run_match()
        enabled_tries = enabled_cuts = 0
        for game in self.games():
            for move in game["moves"]:
                if move["player"] == 0:
                    enabled_tries += sum(move["rfp_tries"])
                    enabled_cuts += sum(move["rfp_cutoffs"])
                else:
                    self.assertEqual(sum(move["rfp_tries"]), 0)
                    self.assertEqual(sum(move["rfp_cutoffs"]), 0)
        self.assertGreater(enabled_tries, 0)
        self.assertGreater(enabled_cuts, 0)
        self.run_match(resume=True)
        self.config["players"][0]["parameters"]["reverse_futility_enabled"] = False
        self.save()
        self.assertIn("contract mismatch", self.run_match(resume=True, good=False).stderr)

    def test_rfp_strict_boolean(self):
        for value in (0, 1, "true", None, []):
            self.config["players"][0]["parameters"]["reverse_futility_enabled"] = value
            self.save()
            self.assertIn("must be a boolean", self.run_match(good=False).stderr)

    def test_rfp_custom_margin_and_depth(self):
        net = self.root / "net.bin"
        net.write_bytes(net.read_bytes()[:-4] + struct.pack("<i", 8000))
        p = self.config["players"][0]["parameters"]
        p.update(reverse_futility_enabled=True, reverse_futility_max_depth=6,
                 reverse_futility_margin_per_depth=100)
        self.config["budget"]["nodes"] = 15000
        self.save()
        self.run_match()
        deep_tries = 0
        for game in self.games():
            for move in game["moves"]:
                if move["player"] == 0:
                    deep_tries += sum(move["rfp_tries"][4:7])
                    self.assertEqual(move["rfp_tries"][7], 0)
                else:
                    self.assertEqual(sum(move["rfp_tries"]), 0)
        self.assertGreater(deep_tries, 0)
        self.run_match(resume=True)
        for field, value in (("reverse_futility_max_depth", 3),
                             ("reverse_futility_margin_per_depth", 150)):
            original = p[field]
            p[field] = value
            self.save()
            self.assertIn("contract mismatch", self.run_match(resume=True, good=False).stderr)
            p[field] = original

    def test_rfp_numeric_validation(self):
        for field, values in (
            ("reverse_futility_max_depth", [0, 11, -1, True, 3.5, "6", None]),
            ("reverse_futility_margin_per_depth", [-1, 1000001, True, 100.5, "100", None])):
            for value in values:
                with self.subTest(field=field, value=value):
                    self.config["players"][0]["parameters"][field] = value
                    self.save()
                    self.assertIn(field, self.run_match(good=False).stderr)
            del self.config["players"][0]["parameters"][field]

    def test_rfp_omitted_is_explicit_false(self):
        self.run_match()
        before = (self.root / "run/games.jsonl").read_bytes()
        for player in self.config["players"]:
            player["parameters"]["reverse_futility_enabled"] = False
            player["parameters"]["reverse_futility_max_depth"] = 3
            player["parameters"]["reverse_futility_margin_per_depth"] = 150
            player["parameters"]["reverse_futility_margin_model"] = "linear"
        self.save()
        self.run_match(resume=True)
        self.assertEqual(before, (self.root / "run/games.jsonl").read_bytes())

    def test_rfp_nonlinear_model_and_resume(self):
        net = self.root / "net.bin"
        net.write_bytes(net.read_bytes()[:-4] + struct.pack("<i", 8000))
        p = self.config["players"][0]["parameters"]
        p.update(reverse_futility_enabled=True, reverse_futility_margin_model="tt_nonlinear")
        self.config["budget"]["nodes"] = 15000
        self.save()
        self.run_match()
        tries = hits = 0
        for game in self.games():
            for move in game["moves"]:
                self.assertEqual(len(move["rfp_tries"]), 11)
                if move["player"] == 0:
                    tries += sum(move["rfp_tries"])
                    hits += sum(move["rfp_tt_hits"])
                else:
                    self.assertEqual(sum(move["rfp_tries"]), 0)
        self.assertGreater(hits, 0)
        self.assertGreater(tries, hits)
        p["reverse_futility_max_depth"] = 10
        self.save()
        self.run_match(resume=True)  # omitted nonlinear depth means 10
        p["reverse_futility_margin_model"] = "linear"
        self.save()
        self.assertIn("contract mismatch", self.run_match(resume=True, good=False).stderr)

    def test_rfp_invalid_model(self):
        for value in ("sf", 1, True, None, []):
            self.config["players"][0]["parameters"]["reverse_futility_margin_model"] = value
            self.save()
            self.assertIn("reverse_futility_margin_model", self.run_match(good=False).stderr)

    def test_network_bytes_and_opening_bytes_are_frozen(self):
        self.run_match()
        net = self.root / "net.bin"
        before = net.read_bytes()
        net.write_bytes(before[:-1] + b'\x01')
        self.assertIn("contract mismatch", self.run_match(resume=True, good=False).stderr)
        net.write_bytes(before)
        with (self.root / "openings.fen").open("a") as f: f.write("\n")
        self.assertIn("contract mismatch", self.run_match(resume=True, good=False).stderr)

    def test_stop_file_resume_and_lock(self):
        run = self.root / "run"
        run.mkdir()
        # A fresh run refuses arbitrary files; initialize via a complete run.
        self.run_match()
        (run / "games.jsonl").write_text("")
        (run / "STOP").touch()
        self.run_match(resume=True)
        self.assertEqual(json.loads((run / "status.json").read_text())["status"], "stopped")
        (run / "STOP").unlink()
        self.run_match(resume=True)
        if os.name == "posix":
            import fcntl
            with (run / "run.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertIn("locked", self.run_match(resume=True, good=False).stderr)

    @unittest.skipUnless(os.name == "posix", "POSIX signals")
    def test_signal_finishes_pair(self):
        self.config["budget"]["nodes"] = 1000
        self.config["adjudication"]["maxmoves"] = 10
        self.save()
        process = subprocess.Popen(self.command(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.assertIn("game=1", process.stdout.readline())
            process.send_signal(signal.SIGTERM)
            out, err = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, out + err)
            self.assertEqual(len(self.games()), 2)
            self.assertEqual(json.loads((self.root / "run/status.json").read_text())["status"], "stopped")
            self.run_match(resume=True)
            self.assertEqual(len(self.games()), 4)
        finally:
            if process.poll() is None: process.kill(); process.wait()

    def test_invalid_config_and_missing_net(self):
        for field, value in [("budget", {"mode": "game_allowance", "nodes": 300}),
                             ("max_pairs", -1), ("typo", True), ("weights", "missing.bin")]:
            with self.subTest(field=field):
                original = copy.deepcopy(self.config)
                self.config[field] = value; self.save()
                self.run_match(name=field, good=False)
                self.config = original

    @unittest.skipUnless(os.name == "posix", "POSIX kill")
    def test_hard_kill_restarts_unfinished_game(self):
        self.config["budget"]["nodes"] = 10000
        self.config["adjudication"]["maxmoves"] = 8
        self.save()
        process = subprocess.Popen(self.command(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.assertIn("game=1", process.stdout.readline())
            process.kill(); process.communicate(timeout=10)
        finally:
            if process.poll() is None: process.kill(); process.wait()
        self.run_match(resume=True)
        self.run_match(name="uninterrupted")
        resumed, uninterrupted = self.games(), self.games("uninterrupted")
        for records in (resumed, uninterrupted):
            for g in records:
                g.pop("elapsed_ms")
                for m in g["moves"]: m.pop("elapsed_ms")
        self.assertEqual(resumed, uninterrupted)

    def test_bad_openings_rejected(self):
        for content in [START+"\n"+START+"\n", "8/8/8/8/8/8/8/8 w - - 0 1\n",
                        "7k/8/5K2/8/8/8/P7/8 w K - 0 1\n",
                        "7k/8/5K2/8/8/8/P7/8 w - - -1 1\n"]:
            (self.root / "openings.fen").write_text(content)
            self.run_match(good=False)

    def test_exhaustion_and_different_depths(self):
        self.config["max_pairs"] = 3
        self.config["players"][0]["parameters"]["futility_margins"] = []
        self.config["players"][1]["parameters"]["futility_margins"] = [0]*7
        self.save(); self.run_match()
        self.assertEqual(json.loads((self.root / "run/results.json").read_text())["status"], "openings_exhausted")

    def test_legacy_collector(self):
        result = subprocess.run([str(BIN), "--fen-file", str(self.root / "openings.fen"),
            "--output", str(self.root / "training.csv"), "--depth", "1", "--max-plies", "2", "--seed", "1"],
            text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "training.csv").read_text().startswith("eval_fen,score,result\n"))


if __name__ == "__main__": unittest.main()
