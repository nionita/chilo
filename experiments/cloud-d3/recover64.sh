#!/bin/bash
set -eu
cd /home/ubuntu/chilo-d3-nodes-20261220
./run.sh check
sed -e 's/int(total)==cap and len(trace)<depth/((int(total)==cap and len(trace)<depth) or (len(trace)==depth==64 and int(completed)==int(total)))/' -e '/^    return dict(trace=/i\    if len(trace)==64:\n        print("Depth limit",root["id"],lane,cap,total)\n        return dict(trace=trace,nodes=int(total),cuts=list(map(int,cuts)),depth_limit=True)' run.py > resume64.py
echo '157cf9cb139eec1f65879de0045306a577d8e1aa34b8422ccd2837e0a784d646  resume64.py' | sha256sum -c -
nohup python3 -u resume64.py full --resume >> progress.log 2>&1 </dev/null &
