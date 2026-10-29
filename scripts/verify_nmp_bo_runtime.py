#!/usr/bin/env python3
"""Tiny synthetic ARD/checkpoint qualification, never launches an engine."""
import argparse
import json
import math
import time

import run_nmp_bo as bo


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True)
    a=p.parse_args();c=json.load(open(a.config))
    start=time.monotonic();opt=bo.optimizer(c)
    for o,m,b in c['bootstrap']:
        opt.tell([o,m,b],(o/400)**2+((m-17)/25)**2+(b-3)**2,noise_variance=0.)
    state=opt.get_state()
    candidates=bo.np.asarray([[0,17,3],[-20,18,3],[100,10,2]],dtype=float)
    s=opt.ask(candidates=candidates,return_info=True)
    replay=bo.BayesianOptimizer.from_state(state).ask(candidates=candidates,return_info=True)
    assert s.x.tolist()==replay.x.tolist() and s.mean==replay.mean and s.std==replay.std
    assert all(math.isfinite(v) for v in (s.mean,s.std,s.acquisition_value))
    print(json.dumps({'status':'qualified','numpy':bo.np.__version__,'checkpoint_replay':True,
                      'model':bo.MODEL,'elapsed_s':time.monotonic()-start},indent=2))


if __name__=='__main__':main()
