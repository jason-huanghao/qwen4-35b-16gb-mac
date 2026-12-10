#!/bin/zsh
# Qwen4-35B-A3B STQ-4bpw on a 16 GB Apple Silicon Mac: SSD expert streaming + MTP + low expert-cache bias.
# Needs the GPU wired limit raised first (resets at every reboot):  sudo sysctl iogpu.wired_limit_mb=12288
#
# sushi refuses a load whose budget does not fit the memory free at that moment, and then keeps running
# without a model. So this tries the fastest budget first and steps down until one loads.
#   ENGINE=mlx|cooler    Qwen4 engine. With sushi 1.9.3+ (MAIN) the default is sushi's MLX engine (--qwen-mlx-engine)
#                        at 11 GiB: on this Mac it writes answers 5-17% faster than Sushi Cooler at 12 GiB (median
#                        about +8%, also at 30k-token prompts), scores closer to the reference model (KLD 0.044
#                        against 0.055), needs 1 GiB less memory and did not swap; it reads prompts 4-6% slower.
#                        On 1.9.2 the MLX engine gained only +4% and read prompts 5-20% slower, so there the default
#                        stays Sushi Cooler. ENGINE=cooler suits work that is mostly reading long documents.
#   BUDGET=11 ...        use one budget only (or a list: BUDGET="11 10.5")
#   CHUNK=4096 ...       read long prompts 15-28% faster, write answers about 4% slower (sushi main build)
#   PREFIX_MEM=1GB ...   RAM for reusing repeated prompt prefixes (default 512MB, enough for ~23k tokens).
#                        sushi's SSD prefix tier is turned off: it rewrites ~/.sushi/kv-cache on every new
#                        prompt, which wears the SSD. Beyond the RAM cap a prefix is just read again.
#   CTX / BIAS / PORT / MODEL override the rest; extra arguments go to `sushi serve`.
#
# Which sushi (SUSHI=<path> forces one):
#   1. MAIN: sushi main 59c28a5 (1.9.3-dev2) built from source. It has 8 SSD readers built in (PR #763) and newer
#      Qwen4 kernels: against FAST about +6% decode and +2-3% prompt reading, same tools/code scores.
#   2. FAST: the self-built 1.9.2 with SUSHI_FILL_WORKERS, run with READERS readers (default 8).
#   3. the Homebrew sushi.
MODEL=${MODEL:-$HOME/.sushi/models/beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw}
PORT=${PORT:-12345}
MAIN=${MAIN:-$HOME/qwen4-35b-local/third_party/sushi-main/zig-out/bin/sushi}
FAST=${FAST:-$HOME/qwen4-35b-local/third_party/sushi/zig-out/fw/sushi}
if [[ -z $SUSHI ]]; then
  if [[ -x $MAIN ]] && $MAIN --version >/dev/null 2>&1; then
    SUSHI=$MAIN
  elif [[ -x $FAST ]] && [[ $($FAST --version 2>/dev/null | head -1) == "sushi 1.9.2" ]]; then
    SUSHI=$FAST; export SUSHI_FILL_WORKERS=${READERS:-8}
  else
    SUSHI=/opt/homebrew/bin/sushi; echo "serve-qwen4: using the Homebrew sushi (no self-built sushi found)"
  fi
fi
echo "serve-qwen4: $($SUSHI --version 2>/dev/null | head -1) at $SUSHI"
if [[ -z $ENGINE ]]; then
  [[ $($SUSHI --version 2>/dev/null | head -1) == "sushi 1.9."[0-2]* ]] && ENGINE=cooler || ENGINE=mlx
fi
if [[ $ENGINE == cooler ]]; then
  engine=() budgets=(${=BUDGET:-12 11.5 11})
else
  engine=(--qwen-mlx-engine) budgets=(${=BUDGET:-11 10.5 10})
fi

log=$(mktemp -t sushi-serve) || exit 1
pid= tail_pid=
stop() { [[ -n $pid ]] && kill -TERM $pid 2>/dev/null && wait $pid 2>/dev/null; [[ -n $tail_pid ]] && kill $tail_pid 2>/dev/null; pid= tail_pid=; }
trap 'stop; rm -f $log; exit 130' INT TERM HUP

for budget in $budgets; do
  : > $log
  $SUSHI serve --model "$MODEL" --port "$PORT" \
    --memory-budget-gb $budget \
    --ctx-size ${CTX:-32768} --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant \
    --mtp --expert-cache-bias ${BIAS:-low} \
    --prefill-chunk-max ${CHUNK:-2048} \
    --prefix-cache-disk 0 --prefix-cache-mem ${PREFIX_MEM:-512MB} \
    $engine "$@" > $log 2>&1 &
  pid=$!
  tail -n +1 -f $log &
  tail_pid=$!
  # wait until the model is up, the load is refused, or sushi exits
  while kill -0 $pid 2>/dev/null; do
    if grep -q 'Model ready' $log; then
      echo "serve-qwen4: loaded with a $budget GiB budget on port $PORT ($ENGINE engine)"
      wait $pid; rc=$?
      pid=; stop; rm -f $log; exit $rc
    fi
    grep -qE 'model did not load|model load failed' $log && break
    sleep 1
  done
  sleep 1  # let tail print the reason
  stop
  echo "serve-qwen4: no load with a $budget GiB budget"
done
rm -f $log
echo "serve-qwen4: no budget loaded. Close large apps, and after a reboot run: sudo sysctl iogpu.wired_limit_mb=12288" >&2
exit 1
