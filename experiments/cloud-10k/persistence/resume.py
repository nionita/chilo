"""Supply the root ID required for diagnostic messages in pipeline.extend."""
from pathlib import Path
import sys
out=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(out/'runner'))
from grade import setup,grader
from pipeline import extend,verified

verified(out/'contract','c30320cdf0c43f16b7d54d538089911790c9467819865e8cff32926a40b7bf56')
setup()
grader.extend=lambda pkg,root,job: extend(pkg,root,dict(job,id=root['id']))
grader.run(out)
