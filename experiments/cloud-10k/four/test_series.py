import unittest
import series


class TestPair(unittest.TestCase):
    def test_scoring(self):
        series.arms=[['a','b']]
        series.book=['a b c d']
        for white in ('ab','ba'):
            for r in ('1-0','1/2-1/2','0-1'):
                for s in ('1-0','1/2-1/2','0-1'):
                    text=''.join(f'[White "{w}"]\n[Black "{b}"]\n[FEN "a b c d 0 1"]\n[Result "{v}"]\n[Termination "normal"]\n'
                                 for w,b,v in zip(white,white[::-1],(r,s)))
                    points={'1-0':2,'1/2-1/2':1,'0-1':0}
                    self.assertEqual(series.validate(0,text),2+(points[r]-points[s])*(1 if white=='ab' else -1))
                    with self.assertRaises(RuntimeError):
                        series.validate(0,text.replace('a b c d','bad'))
