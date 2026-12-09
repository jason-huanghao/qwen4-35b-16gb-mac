#!/bin/zsh
# Qwen4 expert read-ahead (fork branch perf/qwen4-expert-prefetch): same binary, --ssd-prefetch off vs on, interleaved.
cd ${0:a:h}
S=${S:-$HOME/src/sushi-fork/zig-out/bin/sushi}
base=(--memory-budget-gb 12 --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant --mtp --expert-cache-bias ${BIAS:-low} --prefill-chunk-max 2048)
for r in ${=ROUNDS:-1 2}; do
  for cfg in ${=CFGS:-raoff raon}; do
    f=(); [[ $cfg == raon* ]] && f=(--ssd-prefetch ${PCT:-50})
    m=0; [[ $cfg == *m1 ]] && m=1
    for try in 1 2 3; do
      SUSHI_READ_AHEAD_M=$m SUSHI=$S ./withserver.sh ${cfg}_$r "python3 speed.py ${cfg}_$r; python3 prefill.py ${cfg}_$r" $base $f && break
      sleep 20
    done
    grep -h "expert-spec\] kept\|read-ahead\|prefetch" srv-${cfg}_$r.log srv-${cfg}_$r.out 2>/dev/null | tail -3
  done
done
