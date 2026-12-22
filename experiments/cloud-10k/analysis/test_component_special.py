import unittest
import chess
from component_special import pilot_cases, value


class SpecialTest(unittest.TestCase):
    def test_select_by_original_mass_within_sign_and_piece_group(self):
        rows = [dict(pieces=n,d=d,hits=1,later=0)
                for d in (30,-30) for n in (16,17)]
        rows.extend([dict(pieces=16,d=25,hits=2,later=-20),
                     dict(pieces=17,d=99,hits=7,later=None)])
        self.assertEqual(list(pilot_cases(rows)),[rows[4],*rows[1:4]])

    def test_mover_scores(self):
        board = chess.Board()
        board.push_uci('e2e4')
        self.assertEqual(value(dict(cp=None,mate=-1),board),0)
        self.assertEqual(value(dict(cp=None,mate=2),board),100)
        self.assertGreater(value(dict(cp=100),board),50)
