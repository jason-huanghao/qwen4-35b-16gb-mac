#!/bin/zsh
# Round 4: sushi main against the exact 4bpw teacher (captured with the official 1.9.2), exact and deployed bias.
cd ${0:a:h}
M4=$HOME/.sushi/models/beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw
S=${MAIN:-$HOME/src/sushi-main/zig-out/bin/sushi}
opts=(--memory-budget-gb 10 --kv-quant 8 --qwen-gdn 16 --ctx-size 8192)
score() {
  tag=$1; shift
  $S kld compare --model $M4 --fixture kld-teacher $opts --json results/kld-$tag.json "$@" > kld-$tag.log 2>&1
  echo "== $tag"; [[ -s results/kld-$tag.json ]] && python3 -c "import json;d=json.load(open('results/kld-$tag.json'));print(d['mean_kld'],d['mean_top1'])" || tail -8 kld-$tag.log
}
score main-off --expert-cache-bias off
score main-low --expert-cache-bias low
echo KLDC_DONE
