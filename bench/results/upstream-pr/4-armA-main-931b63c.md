bench.sh: fanctl max failed; the run is not thermally controlled
bench.sh: die at 99 C at the boot
bench.sh: thermal pressure level 0 (0 nominal, 1 moderate, 2 heavy, 3 trapping, 4 sleeping) at the boot
[mem] MLX buffer-pool cap 2048 MB (was 15564 MB)
[mem] MLX command buffers: 40 ops / 40 MB (default, applegpu_g18g); prefill bill +0 MB in flight
[mem] GPU floor 10243 MB (system GPU in use 10243 MB, MLX active 0 MB + cache 0 MB)
[bench] the GPU clock is not monitored: cannot read it (GpuClockUnavailable)
[bench] code corpus: 15612 tokens, model Qwen4-35B-A3B-Sushi-STQ-4bpw
[bench] code 4096 ladder: restored 0, new 4096, prefill 690 tok/s, ttft 6.02 s, decode 45.9 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 4096 repeat: restored 4065, new 31, prefill 66 tok/s, ttft 0.54 s, decode 49.6 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 4096 repeat: restored 4065, new 31, prefill 68 tok/s, ttft 0.54 s, decode 48.5 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 8192 ladder: restored 4065, new 4127, prefill 645 tok/s, ttft 6.49 s, decode 50.5 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 8192 repeat: restored 8161, new 31, prefill 81 tok/s, ttft 0.49 s, decode 56.0 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 8192 repeat: restored 8161, new 31, prefill 88 tok/s, ttft 0.44 s, decode 54.8 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] arms cooldown: 0 s (no fanctl)
[bench] prose corpus: 11052 tokens, model Qwen4-35B-A3B-Sushi-STQ-4bpw
[bench] prose 4096 ladder: restored 0, new 4096, prefill 753 tok/s, ttft 5.48 s, decode 40.1 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 4096 repeat: restored 4065, new 31, prefill 205 tok/s, ttft 0.21 s, decode 44.7 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 4096 repeat: restored 4065, new 31, prefill 227 tok/s, ttft 0.18 s, decode 43.1 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 8192 ladder: restored 4065, new 4127, prefill 770 tok/s, ttft 5.43 s, decode 41.7 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 8192 repeat: restored 8161, new 31, prefill 213 tok/s, ttft 0.22 s, decode 44.2 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 8192 repeat: restored 8161, new 31, prefill 208 tok/s, ttft 0.21 s, decode 43.8 tok/s, mode mtp, gpu 0 MHz unmonitored
# Qwen4-35B-A3B-Sushi-STQ-4bpw bench (Sushi 1.9.3-dev1)

Commit `931b63cc`, binary SHA-256 `e61f610539ca444e` (built 2026-12-09 08:43:37). Hardware: Apple M6 16 GB, AC power, ReleaseFast, `taskpolicy -a`, GPU lock `bench-pr-A-090155-1`, 2026-12-09.

Server flags: --memory-budget-gb 12 --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant --mtp --expert-cache-bias low --prefill-chunk-max 2048. Private SSD prefix cache, one model per server, fans at max with an idle under 50 C before the boot.

GPU clock: not monitored (the IOReport clock was unreadable), so a thermally throttled run would not be flagged.

Protocol: token ids on `/v1/completions`, greedy, `ignore_eos`, 256 decoded tokens a sample (128 on prose). The code arm is one fixed seeded TypeScript corpus; the prose arm is Pride and Prejudice (public domain), where speculative acceptance is lower. Each arm runs in turn on the same server: the 4k request is cold; each later request restores the previous prompt-end point. A decode rung's samples 2 and 3 run right after its ladder request, and the first request counts. The server's own prefill time, the restore time (logged apart) taken out; TTFT is the request wall time minus its decode time. The server's default speculative mode stays on. The server idled 0 s between the arms (die not read).

## Decode (tok/s)

| Rung | Code 1 | Code 2 | Code 3 | Code median | Code mode | Prose 1 | Prose 2 | Prose 3 | Prose median | Prose mode | Prose / code |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---:|
| 4k | 45.9 | 49.6 | 48.5 | 48.5 | mtp | 40.1 | 44.7 | 43.1 | 43.1 | mtp | 0.89 |
| 8k | 50.5 | 56.0 | 54.8 | 54.8 | mtp | 41.7 | 44.2 | 43.8 | 43.8 | mtp | 0.80 |

## Prefill by window, code (tok/s)

| Window | Restored | New | Prefill tok/s | Restore ms | TTFT s | CPU mJ/t | CPU ms/t | Minstr/t | GPU mJ/t | GPU mean MHz |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 to 4,096 | 0 | 4,096 | 690 | 0 | 6.02 | n/a | n/a | n/a | n/a | n/a |
| 4,065 to 8,192 | 4,065 | 4,127 | 645 | 9 | 6.49 | n/a | n/a | n/a | n/a | n/a |

## Prefill by window, prose (tok/s)

| Window | Restored | New | Prefill tok/s | Restore ms | TTFT s | CPU mJ/t | CPU ms/t | Minstr/t | GPU mJ/t | GPU mean MHz |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 to 4,096 | 0 | 4,096 | 753 | 0 | 5.48 | n/a | n/a | n/a | n/a | n/a |
| 4,065 to 8,192 | 4,065 | 4,127 | 770 | 9 | 5.43 | n/a | n/a | n/a | n/a | n/a |

## Decode energy per token

Energy per token (p = prefill, d = decode): CPU mJ, CPU ms and Minstr (millions of instructions) are this process's own work, cut where the prefill ends; the GPU cells are the whole machine's GPU energy over a request that is only a prefill, or a decode repeat (its restore and short prefill included), beside its mean GPU MHz. GPU energy per token rises with the GPU clock and is a record, not a quality or efficiency score.
CPU energy unavailable: the server is another process; --model loads it in this one.
GPU clock unavailable: the IOReport GPU clock could not be read.

Decode energy per token, code arm (median of the rung's samples):

| Rung | CPU mJ/t | CPU ms/t | Minstr/t | GPU mJ/t | GPU mean MHz |
|---|---:|---:|---:|---:|---:|
| 4k | n/a | n/a | n/a | 209.5 | n/a |
| 8k | n/a | n/a | n/a | 191.9 | n/a |

Decode energy per token, prose arm (median of the rung's samples):

| Rung | CPU mJ/t | CPU ms/t | Minstr/t | GPU mJ/t | GPU mean MHz |
|---|---:|---:|---:|---:|---:|
| 4k | n/a | n/a | n/a | 232.3 | n/a |
| 8k | n/a | n/a | n/a | 266.6 | n/a |

## Summary rows

Prefill is the window that ends at the rung; decode is the median of the samples. The code rows are the ones to compare across releases.

| Sushi |  | 4k | 8k |
|---|---|---:|---:|
| **Qwen4-35B-A3B-Sushi-STQ-4bpw** | Prefill | 690 | 645 |
|  | Decode | 48.5 | 54.8 |
| **Qwen4-35B-A3B-Sushi-STQ-4bpw (prose)** | Prefill | 753 | 770 |
|  | Decode | 43.1 | 43.8 |
bench.sh: sushi bench rc=0; raw samples and the server log are in ~/.sushi/runs/bench-pr-A-090155-1
