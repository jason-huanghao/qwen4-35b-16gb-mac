# Round 7: a second drafter (DFlash2 / DMTP) and the Neural Engine

The question: [DMTP](https://arxiv.org/abs/2611.37561) lets the model's native MTP head propose the first draft token and a
DFlash block drafter propose the next six, conditioned on MTP's choice. On Qwen3.6-35B-A3B agent traffic the paper reports
first-token acceptance of 90.17% for native MTP against 79.53% for DFlash, and +18–24% throughput over DFlash, on four
data-center GPUs. Could that, with the drafter on the Mac's idle Neural Engine (ANE), make this 16 GB Mac faster?

Short answer: no. A long draft only pays when verifying it is cheap, and here it is not. The round did turn up a
different gain: sushi's MLX engine.

All numbers: Apple M6, 16 GB, sushi `main` 59c28a5 unless noted, 32k context, interleaved rounds. Raw logs in
`bench/results/round7/`.

## 1. What verifying a long draft costs here

A speculative round runs the big model once over all draft tokens. On a GPU that holds every expert, 8 rows cost little
more than 1. Here every extra row routes about 8 more experts per layer, and most of them are not in the RAM cache.

| Measurement | 1 row | 8 rows |
|---|---:|---:|
| Verify, prompt-lookup rounds (no draft head), Sushi Cooler | 28.8 ms | 70–74 ms |
| Verify, DFlash2 rounds, MLX engine (`SUSHI_DFLASH_TRACE`) | | 68.3 ms |

Each extra row adds about 6 ms, and an 8-row verify costs 2.5× a plain decode step.

## 2. The MTP head, at every draft length (`bench/depth.sh`)

| MTP drafts per round | ms per emitted token | Tokens per round |
|---|---:|---:|
| 1 | 19.8 | 1.84 |
| 2 | 19.9 | 2.30 |
| 3 | 22.3 | 2.44 |
| 4 | 25.3 | 2.46 |
| 6 | 32.6 | 2.40 |
| planner (default) | 21.9 | 2.31 |

Acceptance by position (`SUSHI_MTP_TRACE`): about 0.95, 0.56–0.75, 0.25–0.34, 0.06–0.22. MTP's first token is even
better here than in the paper. Its later ones are poor, which is the gap a block drafter is meant to fill.

## 3. DFlash2 on this Mac

[RadixArk/Qwen4-35B-A3B-Dflash2](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2) is a 395M-parameter drafter for
this model. sushi refused to load it (`DflashCausalBlockUnsupported`): its blocks are causal, and sushi only had
bidirectional ones. A fork branch (`feat/dflash-causal-block`) adds causal block masks, the way SGLang runs such a draft.
On GSM8K-style prompts with 8-row verify it gets 4.07 tokens per verify; the model card reports 5.8 on a GB300. With the
same weights forced bidirectional it gets 3.98, so the mask is right and changes little. DFlash2 runs only on sushi's MLX
engine.

Against MTP (`bench/dflash.sh`, two interleaved rounds):

| Setup | Chat decode tok/s | Math, thinking on, tok/s | Tokens per verify |
|---|---:|---:|---:|
| Sushi Cooler 12 GiB + MTP | 45.1 / 46.6 | 44.9 / 43.8 | 2.2 |
| MLX engine 11 GiB + MTP | 52.3 / 50.1 | 46.9 / 47.0 | 2.2 |
| MLX engine 11 GiB + DFlash2, adaptive width | 41.6 / 41.5 | 49.6 / 49.8 | 2.7 |
| MLX engine 11 GiB + DFlash2, 8 rows | 37.4 / 37.4 | 46.8 / 46.8 | 3.65 |

DFlash2 wins on math by about 6% and loses on chat by about 19%. Not adopted.

sushi's own [PR #595](https://github.com/beamivalice/sushi/pull/595) (open, by the maintainer) already loads this
drafter natively on Sushi Cooler, causal blocks included, with a 4-bit drafter. So the fork branch was not sent as a
second PR. Its build (head f072669, base 233 commits behind main), Cooler at 12 GiB, same binary, two interleaved rounds
(`bench/pr595.sh`):

| Setup | Chat decode tok/s | Math, thinking on, tok/s | Tokens per verify |
|---|---:|---:|---:|
| PR #595, `--mtp` | 40.1 / 43.1 | 37.4 / 39.0 | 2.6 / 2.15 |
| PR #595, `--drafter` DFlash2 | 32.6 / 33.1 | 42.7 / 43.8 | 2.8 / 2.9 |

The same picture: +14% on math, −20% on chat, and both below the MLX engine with MTP on sushi main.

## 4. The drafter on the Neural Engine

The drafter ran on the GPU, through sushi's MLX/Metal code. MLX cannot use the Neural Engine (ANE); apps reach the ANE
only through Core ML. So `ane/dflash2_coreml.py` rebuilds the drafter's body in PyTorch from `src/dflash.zig` and
converts it to Core ML. The body is the 5 layers with their dynamic convolutions, causal block of 8 rows and the
sliding-window context of 2047 rows. The draft head stays on the GPU: it needs the big model's 248k-row output head.

Making it run on the ANE took three changes:

- **fp16 range.** Layer 0's MLP writes values up to 1.3·10⁷ into a few residual channels, and fp16 overflows at 65504.
  The Core ML model carries the residual stream divided by 1024 and scales the SwiGLU input. Against fp32 PyTorch the
  ANE output then agrees to a row cosine of 0.99995 (fp16) and 0.998 (int8 weights). int4 weights break it (cosine 0.64).
- **Scales on activations, not on weights.** Folded into int8 weights, the scales fell into fp16 subnormals, which the
  ANE flushes to zero.
- **No K/V copies for GQA.** Repeating the 2 KV heads for 16 query heads made the attention 8× larger. Grouping the
  queries per KV head instead cut the GPU time from 7.1 to 5.1 ms.

Every op runs on the ANE (Core ML compute plan). Time for one body forward, int8, on an idle machine:

| Context window | ANE | GPU via Core ML | CPU | sushi's MLX body (`SUSHI_DFLASH_TRACE`) |
|---|---:|---:|---:|---:|
| 2047 rows (the drafter's own) | 4.1 ms | 5.1 ms | 6.2 ms | 2.9 ms |
| 255 rows (would change its output) | 2.5 ms | 4.0 ms | 5.1 ms | – |

The attention over 2047 rows of context is the ANE's slow part. Keeping that context in Core ML state rather than
passing it in each call did not change that.

Then the ANE body ran back to back while sushi decoded on the GPU (`bench/ane_contention.sh`; MLX engine 11 GiB + MTP,
interleaved, 4 pairs):

- **GPU decode:** 53.3 → 51.8, 52.5 → 51.4, 52.3 → 49.7 and 46.5 → 47.1 tok/s. About 2% slower, so sharing memory
  bandwidth costs the GPU little.
- **ANE latency:** the median stays at 5.4 ms, but 14–20% of the calls take about 480 ms. Those calls are 93–96% of the
  ANE's time. Alone, the ANE had none above 20 ms. There was no swapping.

So the ANE is not a way to make DFlash2 pay here:

- **Every round waits for it.** Each block starts from the token the previous verify accepted, so the drafter cannot run
  alongside the verify that feeds it.
- **It is slower than the GPU.** The ANE takes 4.1 ms where sushi's GPU takes 2.9 ms.
- **It stalls under GPU load.** About one call in six takes half a second.
- **It saves too little to matter.** Even a free drafter body would lift DFlash2 by about 6% (2.9 of 51 ms per round).
  That leaves it below MTP on chat.

Using it from sushi would also need a Zig → Objective-C → Core ML bridge, and the context K/V would have to cross
between MLX and Core ML every round. Not adopted.

## 5. DMTP, estimated

DMTP needs a trained adapter that feeds MTP's hidden state into the drafter. The authors released one for this model on
2026-12-04: [Piggy12/Qwen4-35B-A3B-dmtp](https://huggingface.co/Piggy12/Qwen4-35B-A3B-dmtp) (718 MB, 359M parameters),
so no training is needed. It is a different drafter from RadixArk's DFlash2, though: hyper-connections (4 streams),
partial rotary positions, a gated attention output, target features from layers 0/10/20/30/39, and a rank-256 adapter
from the MTP hidden state into the first draft slot. sushi `main` loads none of this.

The model card's tokens per verify (bonus token included), against what an 8-row round costs here (about 78 ms: 68 ms
verify, 7 ms drafter, 3 ms MTP head):

| Workload | DMTP tokens per verify | DMTP, estimated tok/s | MTP today, tok/s |
|---|---:|---:|---:|
| GSM8K (math) | 4.62 | ~59 | ~47 |
| HumanEval (code) | 3.82 | ~49 | ~50 |
| Alpaca (chat) | 2.62 | ~34 | ~50 |

So DMTP would pay only for math, and only if sushi picked the drafter per request. Not ported.

## 6. Adopted: sushi's MLX engine (`--qwen-mlx-engine`) at 11 GiB

The MLX engine does not fit at 12 GiB, so it runs at 11 GiB.

| Measurement | Sushi Cooler, 12 GiB | MLX engine, 11 GiB |
|---|---:|---:|
| Chat decode, serve script, 4 rounds (median) | 46.4 | 48.8 |
| Chat decode, serve script, `CHUNK=4096` on MLX | 44.8 / 45.5 | 52.2 / 54.0 |
| Decode at 2.5k / 10k / 20k / 30k-token prompts, round 1 | 42.2 / 44.1 / 43.1 / 42.6 | 47.8 / 50.9 / 46.6 / 49.2 |
| Decode at 2.5k / 10k / 20k / 30k-token prompts, round 2 | 42.1 / 46.9 / 39.2 / 39.6 | 47.4 / 44.5 / 45.7 / 48.2 |
| Prefill of a 12k prompt, tok/s | 826 | 778 (793 with 4096 chunks) |
| KLD / top-1 agreement against exact 4bpw | 0.055 / 93.0% | 0.044 / 94.3% |
| Swap during the long-context runs | about 230 MiB in one of two rounds | none |

- **Gain:** decode +5–17%, closer to the exact model, and 1 GiB less memory.
- **Cost:** prefill 4–6% slower. In an agent turn of 3k new prompt tokens and 500 output tokens, that costs about 0.2 s
  and the faster decode saves about 0.9 s.
- **Homebrew 1.9.2:** the MLX engine gave only +4% decode there, and read prompts 5–20% slower. So
  `scripts/serve-qwen4-4bpw.sh` picks the MLX engine on sushi 1.9.3+ only. `ENGINE=cooler` forces the old setup.
