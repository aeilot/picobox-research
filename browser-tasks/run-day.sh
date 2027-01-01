#!/bin/bash
# One day of measurements. Run it as yourself, not with sudo; it asks for your password once (Docker and CPU governor).
#   ./run-day.sh          check everything, then run in the background. Run it again after an interruption: finished work is kept.
#   ./run-day.sh status   progress        ./run-day.sh stop   stop
cd "$(dirname "$0")" || exit 1; U=browser-day; LOG=$PWD/profile/out/day.log
die(){ echo "STOP: $*" >&2; exit 1; }
purge(){ python3 - "$@" <<'P'
import sys,glob,gzip,json,os
n=0
for d in sys.argv[1:]:
    for f in glob.glob(d+'/*.json.gz'):
        try: o=json.load(gzip.open(f)); good=o.get('ok') and o.get('verified') and (o.get('samples') or o.get('modules'))
        except Exception: good=False
        if not good: os.remove(f); n+=1
print('removed',n,'invalid files')
P
}
worker(){   # every step resumes; invalid results are tried once more
    say(){ echo "== $(date '+%F %T') $*"; }; export PYTHONUNBUFFERED=1; ok=" $(tr '\n' ' ' < profile/out/variants-ok.txt)"
    say "1/4 variants on 39 tasks"; (cd profile; python3 collect.py variants; purge out/variants/*; python3 collect.py variants; python3 analyze_variants.py > out/summary-variants.txt 2>&1)
    for v in base nodraw shell shell-nodraw shell-single-nodraw; do case "$ok" in *" $v "*) say "2/4 all 1,995 scripts under $v"; (cd replay; VARIANT=$v python3 batch.py check 6);; esac; done
    (cd profile; python3 analyze_variants.py > out/summary-variants.txt 2>&1)
    say "3/4 full profile, 981 tasks"; (cd profile; python3 collect.py all; purge out/runs-all; python3 collect.py all; python3 analyze.py runs-all > out/summary-all.txt 2>&1)
    case "$ok" in *" shell "*) say "4/4 full profile under the headless shell"; (cd profile; export VARIANT=shell; python3 collect.py all; purge out/runs-all-shell; python3 collect.py all; python3 analyze.py runs-all-shell > out/summary-all-shell.txt 2>&1);; esac
    say ALL DONE
}
case "$1" in
worker-log) worker >> "$LOG" 2>&1; exit;;
stop) systemctl --user stop $U; docker ps -aq --filter name=bareprof --filter name=bareplay | xargs -r docker rm -f >/dev/null; echo stopped; exit;;
status) echo "service: $(systemctl --user is-active $U)"; grep '^==' "$LOG" 2>/dev/null; echo ...; tail -n 3 "$LOG" 2>/dev/null | cut -c1-200; exit;;
'') ;;
*) die "unknown argument $1";;
esac
[ "$(id -u)" != 0 ] || die "run this without sudo"
systemctl --user is-active -q $U && die "already running; see ./run-day.sh status"
[ "$(cat /sys/class/power_supply/A*/online 2>/dev/null | head -1)" = 0 ] && die "the laptop is on battery; plug it in first"
[ -f replay/out/measure.jsonl ] && [ -d replay/out/compiled ] && [ -d replay/apps ] && [ -d replay/sysfonts ] || die "replay data is missing (see replay/README.md)"
echo "[1/4] Docker and CPU governor (sudo)"; sudo -v || die "sudo is needed"
sudo systemctl start docker || die "Docker did not start"
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor >/dev/null
grep -qv performance /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor && die "the governor is not 'performance'"
docker info >/dev/null 2>&1 || die "no access to Docker; log out and in again so that the docker group applies"
echo "[2/4] images and files"
for i in mcr.microsoft.com/playwright/mcp:v0.0.83 python:3.13-slim; do docker image inspect $i >/dev/null 2>&1 || docker pull -q $i || die "cannot get $i"; done
if [ ! -x replay/headless-shell/chrome-headless-shell-linux64/chrome-headless-shell ]; then   # same Chromium build as in the image, without the browser UI
    t=$(mktemp) && curl -fsSL https://cdn.playwright.dev/builds/cft/155.0.8059.12/linux64/chrome-headless-shell-linux64.zip -o "$t" && echo "aeb9283943ef1f21864ea42ad1201b89f5bcf6a84c3e3d0d641529d251914bed  $t" | sha256sum -c --quiet || die "cannot get the headless shell"
    python3 -I -c "import zipfile,os,sys
z=zipfile.ZipFile(sys.argv[1])
for i in z.infolist():
    p=z.extract(i,sys.argv[2]); m=i.external_attr>>16
    if m: os.chmod(p,m)" "$t" replay/headless-shell; rm -f "$t"; fi
mkdir -p profile/out; [ -x profile/out/nothp ] || gcc -static -O1 -o profile/out/nothp profile/nothp.c || die "cannot build nothp"
docker ps -aq --filter name=bareprof --filter name=bareplay | xargs -r docker rm -f >/dev/null
docker network ls -q --filter name=bareprof --filter name=bareplay | xargs -r docker network rm >/dev/null
echo "[3/4] trying every variant once (about 2 minutes)"; (cd profile && python3 collect.py smoke) || die "the unmodified browser failed; nothing was started"
echo "[4/4] starting in the background"
systemd-run --user --unit=$U --collect -p WorkingDirectory="$PWD" systemd-inhibit --what=sleep:idle:handle-lid-switch --who=$U --why="browser measurements" "$PWD/run-day.sh" worker-log >/dev/null || die "could not start the service"
sleep 5; systemctl --user is-active -q $U || die "the service ended at once; see $LOG"
echo; echo "Running. You can close this terminal, but stay logged in, keep the power plugged in and do not reboot."; echo "Progress: $PWD/run-day.sh status"
