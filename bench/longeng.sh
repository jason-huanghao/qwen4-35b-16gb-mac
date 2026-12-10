#!/bin/zsh
# Long-context decode and memory: Sushi Cooler 12 GiB against the MLX engine at 11 GiB, MTP on, interleaved.
cd ${0:a:h}
S=$PWD/../third_party/sushi-main/zig-out/bin/sushi
base=(--ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --expert-cache-bias low --prefill-chunk-max 2048 --mtp --mtp-head-kv-quant)
for r in ${=ROUNDS:-1 2}; do
  for cfg in ${=CFGS:-cooler12 mlx11}; do
    case $cfg in
      cooler12) f=(--memory-budget-gb 12) ;;
      mlx11) f=(--memory-budget-gb 11 --qwen-mlx-engine) ;;
    esac
    so0=$(vm_stat | awk '/Swapouts/ {gsub(/\./,"",$2); print $2}')
    w0=$(ioreg -c IOBlockStorageDriver -r -w0 | grep -o '"Bytes (Write)"=[0-9]*' | head -1 | cut -d= -f2)
    for try in 1 2 3; do
      SUSHI=$S ./withserver.sh le-${cfg}_$r "python3 longctx.py le-${cfg}_$r" $base $f && break
      sleep 20
    done
    so1=$(vm_stat | awk '/Swapouts/ {gsub(/\./,"",$2); print $2}')
    w1=$(ioreg -c IOBlockStorageDriver -r -w0 | grep -o '"Bytes (Write)"=[0-9]*' | head -1 | cut -d= -f2)
    echo "$cfg $r swapouts=$((so1-so0)) disk_write_mib=$(( (w1-w0)/1048576 ))"
  done
done
