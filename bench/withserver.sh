#!/bin/zsh
# usage: withserver.sh <tag> "<client command>" [sushi serve flags...]
# Boots sushi (the one on the PATH, or $SUSHI) on the 4bpw pack ($MODEL), runs the client command against it, then
# stops it. With PORT set, pass the same port to the client.
cd ${0:a:h}
tag=$1 cmd=$2; shift 2
model=${MODEL:-$HOME/.sushi/models/beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw}
port=${PORT:-12345}
sushi=${SUSHI:-${commands[sushi]:-/opt/homebrew/bin/sushi}}
if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null; then echo "$tag: port $port busy"; exit 1; fi
rm -f srv-$tag.log
$sushi serve --model $model --port $port --temp 0 --prefix-cache-disk 0 \
  --log-file $PWD/srv-$tag.log "$@" > srv-$tag.out 2>&1 &
pid=$!
trap 'kill -TERM $pid 2>/dev/null; wait $pid 2>/dev/null' EXIT INT TERM
for i in {1..600}; do grep -qE 'Model ready|model did not load|model load failed' srv-$tag.out && break; kill -0 $pid 2>/dev/null || break; sleep 1; done
if ! grep -q 'Model ready' srv-$tag.out; then echo "$tag: did not start"; tail -15 srv-$tag.out; exit 1; fi
eval $cmd
rc=$?
grep -h 'expert-stream\] forward=' srv-$tag.log | tail -1 | grep -oE 'hits=[0-9]+/[0-9]+|fill_gbps=[0-9.]+' | tr '\n' ' '
grep -h 'spec-stats\] mode' srv-$tag.log | tail -1 | grep -oE 'avg_per_round=[0-9.]+|per_draft_pct=[0-9.]+%|runtime_disabled=[a-z]+' | tr '\n' ' '
echo; sysctl -n vm.swapusage
exit $rc
