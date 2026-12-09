#!/bin/zsh
# Round 4, stage C: sushi main (1.9.3-dev2, 59c28a5; includes PR #763's 8 readers, Metal 4, Qwen4 kernel work)
# against the deployed self-built 1.9.2 with 8 readers.
#   fw8: deployed 1.9.2 + SUSHI_FILL_WORKERS=8   main: main, Metal 4 auto   m3: main, SUSHI_METAL4=0
#   mainc4k: main with --prefill-chunk-max 4096
# usage: stageC.sh <first round> <last round> [configs...]   EXACT=1 for exact mode (tags get an x prefix)
cd ${0:a:h}
FW=${FW:-$HOME/src/sushi/zig-out/bin/sushi}          # scripts/build-sushi-8readers.sh
MAIN=${MAIN:-$HOME/src/sushi-main/zig-out/bin/sushi}  # scripts/build-sushi-main.sh
base=(--memory-budget-gb 12 --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp --expert-cache-bias low --mtp-head-kv-quant)
P=""
if [[ -n $EXACT ]]; then base=(--memory-budget-gb ${BUDGET:-11.5} --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --no-mtp --expert-cache-bias off); P=x; fi
first=$1 last=$2; shift 2
if (( $# )); then cfgs=($@); else cfgs=(fw8 main m3); fi
run() {
  tag=$1 bin=$2 envs=$3 chunk=$4; echo "== $tag"
  for attempt in 1 2 3; do
    env $=envs SUSHI=$bin ./withserver.sh $tag "python3 speed.py $tag; python3 prefill.py $tag" $base --prefill-chunk-max $chunk > .run-$tag.out 2>&1
    cat .run-$tag.out | grep -v '^{' | grep -v '^\[' ; grep -q 'did not start' .run-$tag.out || break
    echo "$tag: attempt $attempt did not start (memory); retrying"; sleep 45
  done
  sleep 15
}
for r in $(seq $first $last); do
  for c in $cfgs; do
    case $c in
      fw8)     run ${P}fw8_$r $FW SUSHI_FILL_WORKERS=8 2048 ;;
      main)    run ${P}main_$r $MAIN SUSHI_METAL4=auto 2048 ;;
      m3)      run ${P}m3_$r $MAIN SUSHI_METAL4=0 2048 ;;
      mainc4k) run ${P}mainc4k_$r $MAIN SUSHI_METAL4=auto 4096 ;;
    esac
  done
done
echo STAGEC_DONE
