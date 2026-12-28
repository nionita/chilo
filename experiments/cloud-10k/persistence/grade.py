"""Use the existing resumable grid grader with persistence-specific move lists."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'analysis'))
import grid_finish as grader


def need(job,ref):
    moves=set()
    for group in job['last']:
        choices={m for h,m in group}
        choices.update(ref[h-1][1] for h,m in group if h<=len(ref))
        if len(choices)>1:
            moves.update(choices)
    return sorted(moves-job['scores'].keys())


def setup():
    grader.QUEUE='affeeee5f834dc0fb560f72618ffb44eb7e6ee087874cb3bf146b55ebb6a60f8'
    grader.need=need


if __name__=='__main__':
    setup()
    grader.run(Path(sys.argv[1]).resolve())
