"""UCI terminal roots and history lifetime; no matches."""
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release/chilo'))


class EntryTests(unittest.TestCase):
    def test_root_draws_and_repetition_history(self):
        cycle = 'g1f3 g8f6 f3g1 f6g8'
        commands = [
            f'position startpos moves {cycle}', 'go depth 1',
            f'position startpos moves {cycle} {cycle}', 'go depth 1',
            # A FEN alone carries no repetition history.
            'position fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 8 5',
            'go depth 1',
            'position fen 7k/8/8/8/8/8/8/R1K5 w - - 100 1', 'go depth 1',
            'ucinewgame', 'position startpos', 'go depth 1', 'quit',
        ]
        result = subprocess.run([str(BIN), '--sync-search'], input='\n'.join(commands) + '\n',
                                capture_output=True, text=True, check=True, timeout=30)
        moves = [line.split()[1] for line in result.stdout.splitlines() if line.startswith('bestmove ')]
        self.assertEqual(len(moves), 5, result.stdout)
        self.assertNotEqual(moves[0], '0000')
        self.assertEqual(moves[1], '0000')
        self.assertNotEqual(moves[2], '0000')
        self.assertEqual(moves[3], '0000')
        self.assertNotEqual(moves[4], '0000')


if __name__ == '__main__':
    unittest.main()
