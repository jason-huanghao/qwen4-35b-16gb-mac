#!/bin/zsh
# Round 3, stage B: SSD reader count in a self-built sushi 1.9.2 (SUSHI_FILL_WORKERS), against the official build.
#   off: Homebrew sushi   st: self-built, unchanged   wN: self-built with the patch, N readers
# usage: stageB.sh <first round> <last round> [configs...]
cd ${0:a:h}
B=$PWD/../third_party/sushi/zig-out
base=(--memory-budget-gb 12 --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp --expert-cache-bias low --mtp-head-kv-quant --prefill-chunk-max 2048)
# EXACT=1: no MTP and exact routing (output must not depend on timing); tags get an x prefix.
P=""
if [[ -n $EXACT ]]; then base=(--memory-budget-gb ${BUDGET:-11.5} --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --no-mtp --expert-cache-bias off --prefill-chunk-max 2048); P=x; fi
first=$1 last=$2; shift 2
cfgs=(${@:-off st w6 w8 w12 w16})
run() {
  tag=$1 bin=$2 n=$3; echo "== $tag"
  for attempt in 1 2 3; do
    SUSHI=$bin SUSHI_FILL_WORKERS=$n ./withserver.sh $tag "python3 speed.py $tag; python3 prefill.py $tag" $base > .run-$tag.out 2>&1
    cat .run-$tag.out | grep -v '^{' | grep -v '^\[' ; grep -q 'did not start' .run-$tag.out || break
    echo "$tag: attempt $attempt did not start (memory); retrying"; sleep 45
  done
  sleep 15
}
for r in $(seq $first $last); do
  for c in $cfgs; do
    case $c in
      off) run ${P}off_$r /opt/homebrew/bin/sushi "" ;;
      st)  run ${P}st_$r $B/stock/sushi "" ;;
      w*)  run ${P}${c}_$r $B/fw/sushi ${c#w} ;;
    esac
  done
done
echo STAGEB_DONE
