#!/bin/zsh
# Sushi Cooler (deployed, 12 GiB) against sushi's MLX engine (--qwen-mlx-engine) at the budgets that fit, interleaved.
cd ${0:a:h}
S=${S:-$HOME/qwen4-35b-local/third_party/sushi-main/zig-out/bin/sushi}
base=(--ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant --mtp --expert-cache-bias low --prefill-chunk-max 2048)
for r in ${=ROUNDS:-1 2}; do
  for cfg in ${=CFGS:-cooler12 mlx11 mlx115}; do
    case $cfg in
      cooler12) f=(--memory-budget-gb 12) ;;
      mlx11) f=(--memory-budget-gb 11 --qwen-mlx-engine) ;;
      mlx115) f=(--memory-budget-gb 11.5 --qwen-mlx-engine) ;;
    esac
    for try in 1 2 3; do
      SUSHI=$S ./withserver.sh eng_${cfg}_$r "python3 speed.py eng_${cfg}_$r; python3 prefill.py eng_${cfg}_$r" $base $f && break
      sleep 20
    done
  done
done
