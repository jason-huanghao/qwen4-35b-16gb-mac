#!/bin/zsh
# How far do the faster settings drift from exact 4bpw? Teacher = 4bpw with exact routing.
# The 3bpw pack is scored against the same teacher for comparison.
cd ${0:a:h}
D=$HOME/.sushi/models/beamster
M4=$D/Qwen4-35B-A3B-Sushi-STQ-4bpw M3=$D/Qwen4-35B-A3B-Sushi-STQ-3bpw
S=/opt/homebrew/bin/sushi
opts=(--memory-budget-gb 10 --kv-quant 8 --qwen-gdn 16 --ctx-size 8192)
$S kld capture --model $M4 --prompts standard4 --tokens 384 --out kld-teacher $opts > kld-capture.log 2>&1 || { tail -8 kld-capture.log; exit 1; }
score() {
  tag=$1 model=$2; shift 2
  $S kld compare --model $model --fixture kld-teacher $opts --json kld-$tag.json "$@" > kld-$tag.log 2>&1
  echo "== $tag"; [[ -s kld-$tag.json ]] && cat kld-$tag.json || tail -8 kld-$tag.log; echo
}
score exact $M4
score low $M4 --expert-cache-bias low
score med $M4 --expert-cache-bias medium
score 3bpw $M3
echo KLD_DONE
