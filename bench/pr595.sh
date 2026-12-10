#!/bin/zsh
# PR #595 (native Cooler DFlash2) on this Mac: MTP against DFlash2, same binary, interleaved; chat + math.
cd ${0:a:h}
S=${S:-$HOME/qwen4-35b-local/third_party/sushi-595/zig-out/bin/sushi}
DR=${DR:-$HOME/.sushi/models/drafters/Qwen4-35B-A3B-Dflash2}
base=(--ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant --expert-cache-bias low --prefill-chunk-max 2048 --memory-budget-gb ${B:-12})
for r in ${=ROUNDS:-1 2}; do
  for cfg in ${=CFGS:-mtp df}; do
    case $cfg in
      mtp) f=(--mtp) ;;
      df) f=(--drafter $DR) ;;
      df8) f=(--drafter $DR --drafter-min-depth 8 --drafter-max-depth 8) ;;
    esac
    for try in 1 2; do
      SUSHI=$S ./withserver.sh p595_${cfg}_$r "python3 speed.py p595_${cfg}_$r; python3 gsm8k_al.py p595_${cfg}_$r" $base $f && break
      sleep 20
    done
    grep -hE "\[dflash\] loaded|DFlash2|qwen4\] forwards" srv-p595_${cfg}_$r.log | head -3 | cut -c1-200
    grep -h "spec-stats\] mode=" srv-p595_${cfg}_$r.log | python3 -c "
import sys,re
A=Ac=0
for l in sys.stdin:
    g=lambda k: float(re.search(k+r'=([0-9.]+)',l).group(1)); A+=g('attempts'); Ac+=g('accepts')
print(f'$cfg $r rounds={A:.0f} tokens_per_verify={(A+Ac)/max(A,1):.2f}')"
  done
done
