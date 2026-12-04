"""Regression tests for the piece-value sample and evaluator pipeline."""

import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import chess.pgn

from fixed_depth_common import sha256
from measure_nnue_piece_values import (
    EffectStats, build_summary, evaluate_fens, ordering_bounds, perturb, score_effect,
)
from sample_piece_value_roots import (
    board_key, game_partition, game_roots, main as sample_main, opening_key,
)


class PieceValueSamplingTests(unittest.TestCase):
    def test_partition_ignores_setup_counters_and_colors_in_headers(self):
        first = chess.Board("r1b1kb1r/1pq2ppp/p2ppp2/4n1B1/2PNP3/2NB4/PP2QPPP/R4RK1 b kq - 0 1")
        second = first.copy()
        second.halfmove_clock = 2
        second.fullmove_number = 10
        key = opening_key(first, ["h6"])
        self.assertEqual(opening_key(second, ["Be7"]), key)
        self.assertEqual(game_partition(opening_key(second, []), 11), game_partition(key, 11))
        self.assertEqual(board_key(first.fen()), board_key(second.fen()))

    def test_sample_is_reproducible_with_replayable_history(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            pgn = path / "games.pgn"
            games = []
            for index, first_move in enumerate(chess.Board().legal_moves):
                board = chess.Board()
                board.push(first_move)
                game = chess.pgn.Game()
                game.setup(board)
                game.headers["Result"] = "1/2-1/2"
                node = game
                for ply in range(24):
                    moves = list(board.legal_moves)
                    if board.is_game_over():
                        break
                    move = moves[(index + ply * 31) % len(moves)]
                    node = node.add_variation(move)
                    board.push(move)
                games.append(str(game))
            pgn.write_text("\n\n".join(games) + "\n", encoding="utf-8")
            flags = ["--pgn", str(pgn), "--positions", "20", "--heldout-positions", "20"]
            with patch("sys.stdout", new_callable=io.StringIO):
                sample_main([*flags, "--output-dir", str(path / "a")])
                sample_main([*flags, "--output-dir", str(path / "b")])
            seen = {}
            for split in ("development", "heldout"):
                a, b = [path / run / f"{split}.jsonl" for run in ("a", "b")]
                self.assertEqual(sha256(a), sha256(b))
                rows = [json.loads(line) for line in a.read_text().splitlines()]
                self.assertTrue(rows)
                seen[split] = rows
                for row in rows:
                    board = chess.Board(row["start_fen"])
                    for move in row["history"]:
                        board.push_uci(move)
                    self.assertEqual(board.fen(en_passant="fen"), row["fen"])
                    self.assertIn(chess.Move.from_uci(row["played_move"]), board.legal_moves)
                    self.assertLessEqual(sum(other["game_id"] == row["game_id"] for other in rows), 5)
            for field in ("opening_id", "game_id"):
                self.assertTrue({row[field] for row in seen["development"]}.isdisjoint(
                                row[field] for row in seen["heldout"]))
            self.assertTrue({board_key(row["fen"]) for row in seen["development"]}.isdisjoint(
                            board_key(row["fen"]) for row in seen["heldout"]))

    def test_checking_play_is_excluded_from_development(self):
        game = chess.pgn.read_game(io.StringIO("1. e4 f6 2. Qh5+ g6 3. Qd5 e6 1/2-1/2"))
        self.assertEqual([row["ply"] for row in game_roots(game, game.board(), "development")],
                         [0, 1, 4, 5])
        self.assertEqual([row["ply"] for row in game_roots(game, game.board(), "heldout")], [2, 4])


class PieceValueMeasurementTests(unittest.TestCase):
    def test_repairs_castling_and_en_passant_metadata(self):
        root = chess.Board("r3k2r/8/8/3pP3/8/8/8/R3K2R w KQkq d6 0 5")
        changed = chess.Board(perturb(root, (chess.A1, chess.D5)))
        self.assertEqual(changed.castling_xfen(), "Kkq")
        self.assertIsNone(changed.ep_square)
        self.assertEqual(changed.turn, root.turn)
        self.assertEqual(root.castling_xfen(), "KQkq")
        self.assertEqual(root.ep_square, chess.D6)
        self.assertEqual(chess.Board(perturb(root, (chess.A1,))).ep_square, chess.D6)

    def test_rejects_checks_on_either_king(self):
        own_king = chess.Board("k3r3/8/8/8/8/8/4B3/4K3 w - - 0 1")
        opponent_king = chess.Board("4k3/4b3/8/8/8/8/8/K3R3 w - - 0 1")
        self.assertIsNone(perturb(own_king, (chess.E2,)))
        self.assertIsNone(perturb(opponent_king, (chess.E7,)))

    def test_delta_is_a_loss_from_left_side_perspective(self):
        for turn, left in ((chess.WHITE, "white"), (chess.BLACK, "black")):
            self.assertEqual(score_effect(6, -80, turn, left), 86)
        for turn, left in ((chess.BLACK, "white"), (chess.WHITE, "black")):
            self.assertEqual(score_effect(-6, 80, turn, left), 86)

    @patch("measure_nnue_piece_values.subprocess.run")
    def test_evaluator_batches_and_rejects_missing_or_invalid_output(self, run):
        fens = [f"fen {i}" for i in range(257)]
        run.side_effect = [
            subprocess.CompletedProcess([], 0, "1\n" * 256, ""),
            subprocess.CompletedProcess([], 0, "2\n", ""),
        ]
        scores = evaluate_fens("eval_fen", "weights.bin", [*fens, fens[0]])
        self.assertEqual(len(scores), 257)
        self.assertEqual(scores[fens[-1]], 2)
        self.assertEqual(run.call_args_list[0].args[0][:3], ["eval_fen", "--weights", "weights.bin"])
        run.side_effect = None
        for code, output, error in ((0, "", "0 scores"), (0, "error\n", "non-integer"),
                                    (1, "", "eval_fen failed")):
            run.return_value = subprocess.CompletedProcess([], code, output, "bad weights")
            with self.assertRaisesRegex(ValueError, error):
                evaluate_fens("eval_fen", "weights.bin", fens[:1])

    def test_fits_native_table_only_with_coverage(self):
        effect_groups = {}
        values = (126, 430, 430, 640, 1270)
        for piece, value in zip("PNBRQ", values):
            stats = EffectStats()
            for game in range(20):
                for _ in range(5):
                    stats.add({"game_id": str(game), "delta": value, "near_saturation": False})
            effect_groups["single", piece, "all", "0-300"] = stats
        summary = build_summary(effect_groups, 11)
        self.assertTrue(summary["candidate_ready_for_replay"])
        self.assertEqual(summary["tables"]["nnue_candidate"]["values"], values)
        self.assertEqual(summary["strata"][0]["game_bootstrap_ci95"], [430, 430])
        self.assertEqual(ordering_bounds(values)["ranges"]["good_capture"], [899990, 913718])
        self.assertFalse(ordering_bounds((126, 430, 430, 640, 30000))["safe"])
        del effect_groups["single", "Q", "all", "0-300"]
        self.assertFalse(build_summary(effect_groups, 11)["candidate_ready_for_replay"])


if __name__ == "__main__":
    unittest.main()
