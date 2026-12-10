#!/bin/zsh
# MTP draft length sweep: fixed --mtp-min/max-depth k against the planner's own choice (auto) and no MTP.
# Gives the round cost of verifying k drafts (round_ms) and the tokens the MTP head gets accepted per round.
cd ${0:a:h}
S=${S:-$HOME/qwen4-35b-local/third_party/sushi-main/zig-out/bin/sushi}
base=(--memory-budget-gb 12 --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant --expert-cache-bias low --prefill-chunk-max 2048)
for r in ${=ROUNDS:-1}; do
  for cfg in ${=CFGS:-nomtp auto d1 d2 d3 d4 d6}; do
    case $cfg in
      nomtp) f=(--no-mtp) ;;
      auto) f=(--mtp) ;;
      d*) k=${cfg#d}; f=(--mtp --mtp-min-depth $k --mtp-max-depth $k) ;;
    esac
    for try in 1 2 3; do
      SUSHI=$S ./withserver.sh depth_${cfg}_$r "python3 speed.py depth_${cfg}_$r" $base $f && break
      sleep 20
    done
    grep -h "spec-stats\] mode=mtp" srv-depth_${cfg}_$r.log | tail -1 | grep -oE "avg_per_round=[0-9.]+|per_draft_pct=[0-9.]+%|round_ms=[0-9.]+|table=[^ ]+"
  done
done
