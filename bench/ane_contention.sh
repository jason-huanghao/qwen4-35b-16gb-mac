#!/bin/zsh
# Does the Neural Engine running the drafter body back to back slow sushi's GPU decode? Same server, interleaved.
cd ${0:a:h}
S=${S:-$HOME/qwen4-35b-local/third_party/sushi-main/zig-out/bin/sushi}
base=(--ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant --expert-cache-bias low --prefill-chunk-max 2048 --memory-budget-gb 11 --qwen-mlx-engine --mtp)
T=$(mktemp -t contend); trap 'rm -f $T' EXIT
cat > $T <<'IN'
P=${P:-$HOME/qwen4-35b-local/.venv-ane/bin/python}
for r in ${=ROUNDS:-1 2}; do
  python3 speed.py ane_off_$r
  $P -I ../ane/ane_loop.py ${W:-2047} int8 ${UNIT:-CPU_AND_NE} & lp=$!; sleep 8
  python3 speed.py ane_on_$r
  kill -TERM $lp; wait $lp
done
IN
SUSHI=$S ./withserver.sh ane_contend "zsh $T" $base
