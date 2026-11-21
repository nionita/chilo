"""Resolve both preparation presets without building or launching a match."""
import argparse
import copy
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(root / 'scripts'))
import prepare_search_match as prep

control = json.loads((root / 'experiments/profiles/search-01-logquiet.json').read_text())
candidate = copy.deepcopy(control)
candidate['search']['rule50_eval_damping'] = True
profiles = [candidate, control]
for preset in ('cloud-fixed-nodes', 'local-timed'):
    args = argparse.Namespace(output=Path('/tmp/rule50-route-check'), preset=preset,
                              opening_seed=20261117, nodes=120000, pairs=10, tc='10+0.1')
    builds = [{'binary': '/tmp/engine', 'collector': '/tmp/selfplay_collect'}] * 2
    cfg, commands = prep.configurations(args, profiles, builds)
    if preset == 'cloud-fixed-nodes':
        assert cfg['players'][0]['parameters']['rule50_eval_damping'] is True
        assert 'rule50_eval_damping' not in cfg['players'][1]['parameters']
    else:
        assert cfg['engine_a']['options']['option.Rule50EvalDamping'] == 'true'
        assert 'option.Rule50EvalDamping' not in cfg['engine_b']['options']
    print(preset, 'explicit true propagated; omission preserved')
