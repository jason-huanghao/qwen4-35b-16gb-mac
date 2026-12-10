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

## 4. Why the Neural Engine does not help

Time per DFlash2 round (`SUSHI_DFLASH_TRACE`):

| Width | Drafter forward | Draft head | GPU verify | Whole round |
|---|---:|---:|---:|---:|
| adaptive | 2.9 ms | 4.4 ms | 43.2 ms | 51.3 ms |
| 8 rows | 2.9 ms | 4.5 ms | 68.3 ms | 76.5 ms |

- **The drafter is a small share.** It is 10–14% of a round. Even a free drafter would make DFlash2 at most about 17%
  faster.
- **It cannot run alongside the GPU.** Each block starts from the token the previous verify accepted, and conditions on
  the big model's hidden states at that token. So the drafter always waits for the GPU, and the GPU then waits for it.
- **It would not be free on the ANE.** The ANE would stream the drafter's weights at a fraction of the GPU's bandwidth,
  and it would need its own copy of the 248k-row output head. That copy takes RAM away from the expert cache.

Not built.

## 5. DMTP, estimated

DMTP needs a trained adapter that feeds MTP's hidden state into the drafter. No checkpoint exists for this model. The
paper trained it on about 250K sequences on 8 GPUs, which is out of reach on this Mac.

Estimate from the numbers above:

- the paper's +13–28% tokens per verify over DFlash, applied to this Mac: about 4.1–4.6 tokens per 8-row round;
- a round costs about 79 ms: 68 ms verify, 7.4 ms drafter and about 3 ms for the MTP head;
- that gives about 52–59 tok/s, against about 50 for the MLX engine with MTP.

So DMTP might add 5–15% here, if someone trains the adapter.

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
