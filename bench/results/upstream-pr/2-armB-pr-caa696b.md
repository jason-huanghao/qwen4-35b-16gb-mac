bench.sh: fanctl max failed; the run is not thermally controlled
bench.sh: die at 99 C at the boot
bench.sh: thermal pressure level 0 (0 nominal, 1 moderate, 2 heavy, 3 trapping, 4 sleeping) at the boot
[mem] MLX buffer-pool cap 2048 MB (was 15564 MB)
[mem] MLX command buffers: 40 ops / 40 MB (default, applegpu_g18g); prefill bill +0 MB in flight
[mem] GPU floor 850 MB (system GPU in use 850 MB, MLX active 0 MB + cache 0 MB)
[bench] the GPU clock is not monitored: cannot read it (GpuClockUnavailable)
[bench] code corpus: 15612 tokens, model Qwen4-35B-A3B-Sushi-STQ-4bpw
[bench] code 4096 ladder: restored 0, new 4096, prefill 720 tok/s, ttft 5.77 s, decode 48.6 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 4096 repeat: restored 4065, new 31, prefill 73 tok/s, ttft 0.51 s, decode 49.5 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 4096 repeat: restored 4065, new 31, prefill 73 tok/s, ttft 0.49 s, decode 46.9 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 8192 ladder: restored 4065, new 4127, prefill 694 tok/s, ttft 6.02 s, decode 50.7 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 8192 repeat: restored 8161, new 31, prefill 96 tok/s, ttft 0.39 s, decode 53.5 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] code 8192 repeat: restored 8161, new 31, prefill 95 tok/s, ttft 0.40 s, decode 52.0 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] arms cooldown: 0 s (no fanctl)
[bench] prose corpus: 11052 tokens, model Qwen4-35B-A3B-Sushi-STQ-4bpw
[bench] prose 4096 ladder: restored 0, new 4096, prefill 808 tok/s, ttft 5.12 s, decode 36.0 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 4096 repeat: restored 4065, new 31, prefill 202 tok/s, ttft 0.21 s, decode 48.7 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 4096 repeat: restored 4065, new 31, prefill 214 tok/s, ttft 0.20 s, decode 43.7 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 8192 ladder: restored 4065, new 4127, prefill 811 tok/s, ttft 5.16 s, decode 49.5 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 8192 repeat: restored 8161, new 31, prefill 213 tok/s, ttft 0.21 s, decode 46.3 tok/s, mode mtp, gpu 0 MHz unmonitored
[bench] prose 8192 repeat: restored 8161, new 31, prefill 213 tok/s, ttft 0.20 s, decode 55.5 tok/s, mode mtp, gpu 0 MHz unmonitored
# Qwen4-35B-A3B-Sushi-STQ-4bpw bench (Sushi 1.9.3-dev1)

Commit `caa696b2`, binary SHA-256 `b648decc6d0a1032` (built 2026-12-09 08:51:50). Hardware: Apple M6 16 GB, AC power, ReleaseFast, `taskpolicy -a`, GPU lock `bench-pr-B-084902-1`, 2026-12-09.

Server flags: --memory-budget-gb 12 --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant --mtp --expert-cache-bias low --prefill-chunk-max 2048. Private SSD prefix cache, one model per server, fans at max with an idle under 50 C before the boot.

GPU clock: not monitored (the IOReport clock was unreadable), so a thermally throttled run would not be flagged.

Protocol: token ids on `/v1/completions`, greedy, `ignore_eos`, 256 decoded tokens a sample (128 on prose). The code arm is one fixed seeded TypeScript corpus; the prose arm is Pride and Prejudice (public domain), where speculative acceptance is lower. Each arm runs in turn on the same server: the 4k request is cold; each later request restores the previous prompt-end point. A decode rung's samples 2 and 3 run right after its ladder request, and the first request counts. The server's own prefill time, the restore time (logged apart) taken out; TTFT is the request wall time minus its decode time. The server's default speculative mode stays on. The server idled 0 s between the arms (die not read).

## Decode (tok/s)

| Rung | Code 1 | Code 2 | Code 3 | Code median | Code mode | Prose 1 | Prose 2 | Prose 3 | Prose median | Prose mode | Prose / code |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---:|
| 4k | 48.6 | 49.5 | 46.9 | 48.6 | mtp | 36.0 | 48.7 | 43.7 | 43.7 | mtp | 0.90 |
| 8k | 50.7 | 53.5 | 52.0 | 52.0 | mtp | 49.5 | 46.3 | 55.5 | 49.5 | mtp | 0.95 |

## Prefill by window, code (tok/s)

| Window | Restored | New | Prefill tok/s | Restore ms | TTFT s | CPU mJ/t | CPU ms/t | Minstr/t | GPU mJ/t | GPU mean MHz |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 to 4,096 | 0 | 4,096 | 720 | 0 | 5.77 | n/a | n/a | n/a | n/a | n/a |
| 4,065 to 8,192 | 4,065 | 4,127 | 694 | 9 | 6.02 | n/a | n/a | n/a | n/a | n/a |

## Prefill by window, prose (tok/s)

| Window | Restored | New | Prefill tok/s | Restore ms | TTFT s | CPU mJ/t | CPU ms/t | Minstr/t | GPU mJ/t | GPU mean MHz |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 to 4,096 | 0 | 4,096 | 808 | 0 | 5.12 | n/a | n/a | n/a | n/a | n/a |
| 4,065 to 8,192 | 4,065 | 4,127 | 811 | 10 | 5.16 | n/a | n/a | n/a | n/a | n/a |

## Decode energy per token

Energy per token (p = prefill, d = decode): CPU mJ, CPU ms and Minstr (millions of instructions) are this process's own work, cut where the prefill ends; the GPU cells are the whole machine's GPU energy over a request that is only a prefill, or a decode repeat (its restore and short prefill included), beside its mean GPU MHz. GPU energy per token rises with the GPU clock and is a record, not a quality or efficiency score.
CPU energy unavailable: the server is another process; --model loads it in this one.
GPU clock unavailable: the IOReport GPU clock could not be read.

Decode energy per token, code arm (median of the rung's samples):

| Rung | CPU mJ/t | CPU ms/t | Minstr/t | GPU mJ/t | GPU mean MHz |
|---|---:|---:|---:|---:|---:|
| 4k | n/a | n/a | n/a | 223.4 | n/a |
| 8k | n/a | n/a | n/a | 195.7 | n/a |

Decode energy per token, prose arm (median of the rung's samples):

| Rung | CPU mJ/t | CPU ms/t | Minstr/t | GPU mJ/t | GPU mean MHz |
|---|---:|---:|---:|---:|---:|
| 4k | n/a | n/a | n/a | 223.4 | n/a |
| 8k | n/a | n/a | n/a | 209.8 | n/a |

## Summary rows

Prefill is the window that ends at the rung; decode is the median of the samples. The code rows are the ones to compare across releases.

| Sushi |  | 4k | 8k |
|---|---|---:|---:|
| **Qwen4-35B-A3B-Sushi-STQ-4bpw** | Prefill | 720 | 694 |
|  | Decode | 48.6 | 52.0 |
| **Qwen4-35B-A3B-Sushi-STQ-4bpw (prose)** | Prefill | 808 | 811 |
|  | Decode | 43.7 | 49.5 |
bench.sh: sushi bench rc=0; raw samples and the server log are in ~/.sushi/runs/bench-pr-B-084902-1
