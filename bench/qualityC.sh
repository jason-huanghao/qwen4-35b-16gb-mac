#!/bin/zsh
# Round 4: tools + code quality suite, deployed flags, deployed 1.9.2 (8 readers) vs sushi main, interleaved.
cd ${0:a:h}
FW=${FW:-$HOME/src/sushi/zig-out/bin/sushi}
MAIN=${MAIN:-$HOME/src/sushi-main/zig-out/bin/sushi}
base=(--memory-budget-gb 12 --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp --expert-cache-bias low --mtp-head-kv-quant --prefill-chunk-max 2048)
for r in 1 2; do
  for c in fw8 main; do
    [[ $c == fw8 ]] && bin=$FW || bin=$MAIN
    for attempt in 1 2 3; do
      SUSHI_FILL_WORKERS=8 SUSHI=$bin ./withserver.sh q${c}_$r "python3 quality.py ${c}_$r --only tools; python3 quality.py ${c}_${r}c --only code" $base > .run-q${c}_$r.out 2>&1
      grep -q 'did not start' .run-q${c}_$r.out || break; sleep 45
    done
    echo "== q${c}_$r"; grep -vE '^\{|^\[' .run-q${c}_$r.out | tail -4; sleep 15
  done
done
echo QUALC_DONE
