#!/bin/zsh
# A7: does MTP still pay at long context? Deployed flags on sushi main, MTP on vs off, interleaved rounds.
cd ${0:a:h}
S=${SUSHI_MAIN:-$HOME/src/sushi-main/zig-out/bin/sushi}
base=(--memory-budget-gb 12 --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --expert-cache-bias low --prefill-chunk-max 2048)
for r in ${=ROUNDS:-1 2}; do
  for cfg in mtp nomtp; do
    if [[ $cfg == mtp ]]; then f=(--mtp --mtp-head-kv-quant); else f=(--no-mtp); fi
    for try in 1 2 3; do
      SUSHI=$S ./withserver.sh lc-${cfg}_$r "python3 longctx.py ${cfg}_$r" $base $f && break
      sleep 20
    done
  done
done
