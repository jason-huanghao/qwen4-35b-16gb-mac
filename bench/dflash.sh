#!/bin/zsh
# DFlash2 drafter (RadixArk Qwen4-35B-A3B-Dflash2, causal block; fork branch feat/dflash-causal-block) against MTP.
# Chat (speed.py, thinking off) and math (gsm8k_al.py, thinking on), interleaved rounds.
cd ${0:a:h}
S=${S:-$HOME/qwen4-35b-local/third_party/sushi-pr/zig-out/bin/sushi}
DR=${DR:-$HOME/.sushi/models/drafters/Qwen4-35B-A3B-Dflash2}
base=(--ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant --expert-cache-bias low --prefill-chunk-max 2048)
for r in ${=ROUNDS:-1 2}; do
  for cfg in ${=CFGS:-cooler12mtp mlx11mtp mlx11df}; do
    case $cfg in
      cooler12mtp) f=(--memory-budget-gb 12 --mtp) ;;
      mlx11mtp) f=(--memory-budget-gb 11 --qwen-mlx-engine --mtp) ;;
      mlx11df) f=(--memory-budget-gb 11 --qwen-mlx-engine --drafter $DR) ;;
      mlx11df8) f=(--memory-budget-gb 11 --qwen-mlx-engine --drafter $DR --drafter-min-depth 8 --drafter-max-depth 8) ;;
    esac
    for try in 1 2 3; do
      SUSHI=$S ./withserver.sh df_${cfg}_$r "python3 speed.py df_${cfg}_$r; python3 gsm8k_al.py df_${cfg}_$r" $base $f && break
      sleep 20
    done
    grep -h "spec-stats\] mode=" srv-df_${cfg}_$r.log | python3 -c "
import sys,re
A=Ac=0
for l in sys.stdin:
    g=lambda k: float(re.search(k+r'=([0-9.]+)',l).group(1)); A+=g('attempts'); Ac+=g('accepts')
print(f'$cfg $r rounds={A:.0f} tokens_per_verify={(A+Ac)/max(A,1):.2f}')"
  done
done
