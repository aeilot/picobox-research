#!/bin/bash
# ./all.sh: the 39-task detailed run, then every task. ./all.sh detailed: only the first part.
# Both resume; invalid files are removed and tried once more.
cd "$(dirname "$0")"; say(){ echo "== $(date '+%F %T') $*"; }
purge(){ python3 - "$1" <<'P'
import sys,glob,gzip,json,os
n=0
for f in glob.glob(f'out/{sys.argv[1]}/*.json.gz'):
    try: o=json.load(gzip.open(f)); good=o.get('ok') and o.get('verified') and (o.get('samples') or o.get('modules'))
    except Exception: good=False
    if not good: os.remove(f); n+=1
print('removed',n,'invalid files from',sys.argv[1])
P
}
while pgrep -u "$USER" -f 'collect.py 39 2' >/dev/null; do sleep 10; done
purge runs; say detailed; python3 -u collect.py 39 2
python3 analyze.py runs > out/summary-39.txt 2>&1
[ "$1" = detailed ] && { say 'STOPPED after the detailed run'; exit; }
purge runs-all; say all; python3 -u collect.py all; purge runs-all; say 'all, second try'; python3 -u collect.py all
python3 analyze.py runs-all > out/summary-all.txt 2>&1; say ALL DONE
