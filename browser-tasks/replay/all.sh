#!/bin/bash
# Everything after fetch.py, convert.py and fonts.py. Every step resumes, so this can be stopped and started again.
#   LANES=6 REPS=4 ONE_CPU=3 TWO_CPUS=3,4 SERVER_CPU=1 ./all.sh
cd "$(dirname "$0")"; L=${LANES:-6}; say(){ echo "== $(date '+%F %T') $*"; }
while pgrep -u "$USER" -f 'python3 batch.py' >/dev/null; do sleep 10; done   # an earlier batch is still running
for m in qualify tolerant hold observe; do say $m; python3 batch.py $m $L || { say "$m FAILED"; exit 1; }; done
while pgrep -u "$USER" -f 'python3 run.py' >/dev/null; do sleep 10; done     # the timed runs need the machine to themselves
say measure; REPS=${REPS:-4} python3 measure.py || { say "measure FAILED"; exit 1; }
python3 analyze_batch.py > out/batch.txt 2>&1; python3 analyze_measure.py > out/measure.txt 2>&1; say ALL DONE
