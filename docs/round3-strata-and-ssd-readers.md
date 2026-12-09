# Round 3: Strata verified, and the plan from here

Apple M6, 16 GB, 2026-12-09. Speeds are medians of 2–3 runs; run-to-run noise is about 10%.

## 1. What was verified about Strata

Strata's Metal engine was built from source (a separate checkout, 35B model shape) and run on the same Unsloth UD-Q4_K_M weights as the Splash trial, with a 6.5 GB expert cache, 32k context, no MTP (Strata turns drafting off on streaming Macs).

| Strata setting | Decode tok/s | Prefill tok/s (12k) | Gain from this step |
|---|---:|---:|---|
| Read-ahead off, three reads per expert | 21.1 | 475 | baseline |
| + next-layer read-ahead | 21.6 | 488 | +2% / +3% |
| + one-read-per-expert file | 22.5 | 506 | +4% / +4% (its docs: +17% / +30% on a 32 GB M4) |
| + prompt chunks of 4096 | 22.8 | 927 | prefill +83% |
| Strata's own default (2.4 GB cache) | 14.0 | 412 | |

Like for like (exact routing, no MTP):

| | Decode | Prefill (12k) |
|---|---:|---:|
| Strata, all of the above | 22.8 | 927 |
| sushi, chunk 2048 | **25.5** | 837 |
| sushi, chunk 4096 (11.5 GiB) | 24.8 | **1014** |
| sushi, deployed (MTP + low bias, chunk 2048) | **41.4** | 772 |

Other findings:
- Strata's `.strata` packs (Compact, Balanced, Ultra) are not streamed by its Mac engine: it maps the whole expert file and reads every page at start. They were not downloaded.
- Its tool for the one-read-per-expert file assumes the 48-layer model and fails on this one. Patched locally with `--layers 40 --experts 256`; the result verified identical to the source.
- sushi's `--drafter` (DFlash2) refuses this model's draft file (`DflashCausalBlockUnsupported`).

## 2. What this means for our setup

| Strata idea | Worth porting? | Reason |
|---|---|---|
| Next-layer read-ahead | **No** | +2–3% in Strata itself, and sushi would need a new prefetcher |
| One read per expert | **No** | +4%, and it needs a new pack format and loader |
| Wide prompt chunks | Already have it | `CHUNK=4096` |
| No drafting while streaming | **No** | MTP gives sushi about +60% |
| More SSD readers (Strata uses 6, sushi 4) | **Test it** | the one cheap exact change left |

How much faster reading can matter, from sushi's own counters in the deployed setup:

| | Share of time waiting on SSD fills | Fill rate | Best possible gain from faster fills |
|---|---:|---:|---|
| Decode | 15–20% | 3.2–3.5 GB/s | about +3–8% |
| Prefill | about 49% | 5.25 GB/s (SSD limit 7.1) | about +5–13% |

The rest is GPU work. There is no large gain left in the I/O path on this Mac.

## 2b. nanoattention checked (2026-12-09, v0.3.76)

[nanoattention](https://github.com/justrach/nanoattention) runs Qwen4-35B-A3B (MLX 4-bit, about 32 GB) with the DFlash2 draft through its own Metal kernels. It memory-maps the whole checkpoint and makes it GPU-resident (`weights.Store.resident`); it has no SSD expert streaming. Its guide recommends 48 GB of RAM or more, so it cannot run on this 16 GB Mac. Its ideas, one by one:

| Idea | Its figure | Our situation |
|---|---|---|
| DFlash2 block drafter | M4 Pro: 80–108 tok/s against 79–85 without it (+0–31%) | sushi refuses this draft (`DflashCausalBlockUnsupported`); already in the upstream request. Each verify round of up to 8 rows also needs more distinct experts per layer from the SSD. Our MTP already gives about 1.7× (25.5 → 42.9). |
| Saved KV + GDN state for repeated prefixes ("cartridges") | switch TTFT 24 s → 0.3 s | sushi has this: SSD prefix cache, on by default. Verified in round 1: 4439 of 4533 prompt tokens restored on pi's second request. |
| Drafting by copying n-grams from the history | big on repeated code, 22.8 tok/s on a real 5-turn session | sushi has this: prompt-lookup drafts inside MTP rounds, on by default (`--no-mtp-lookup` turns it off). |
| Hand-tuned decode, prefill and verify kernels | +35–40% raw decode on M4 Pro, 2.1× on M1 Max, over its own earlier kernels | Written for its own engine with the model fully resident. sushi's GPU kernels are its own (Cooler); porting means rewriting sushi's GPU path. GPU work is about 77% of our decode time, so this is where real headroom is, but it is upstream work. |
| FP32 prefill for accuracy | KL 0.016 against its own FP16 prefill | A quality fix for its kernels; our quality is measured directly (tools and code tests). |

Nothing here is new and doable on this Mac, so the plan below is unchanged.

## 3. Plan

**Stage A: untried exact flags (no downloads). Done, nothing adopted.** `bench/stageA.sh`, three interleaved rounds. Bar: decode not lower and prefill +10%, or decode +5%.

| Setting | Decode | Prefill (12k) | Result |
|---|---:|---:|---|
| Deployed | 42.9 | 786 | |
| Prefill chunk 3072 at 12 GiB | | | refused at load in all three rounds |
| MTP head KV in bf16 | 43.7 | 777 | +2%, within noise |

**Stage B: more SSD readers in sushi. Done, adopted: 8 readers.** (Original plan follows; results are below it.)
1. Build sushi v1.9.2 unchanged from source in a separate checkout. The Homebrew install stays untouched.
2. Check the self-build matches the official one: speed within noise, same greedy output with exact routing.
3. Make the reader count (`FILL_WORKERS = 4`, a build-time constant) settable by an environment variable. Test 4, 6, 8 and 16 in three interleaved rounds.
4. Adopt only if decode gains at least 4% or prefill at least 10%, nothing else gets slower, and greedy output is identical. Then the serve script uses the self-built binary, with the official one as fallback.

Downloads for stage B, about 300 MB: sushi source (github.com/beamivalice/sushi), its MLX and MLX-C submodules (github.com/ml-explore), the Zig 0.17.1 compiler (ziglang.org, checksum-checked by sushi's script), and the small libraries MLX's build fetches.

**Stage B results** (medians of 3 interleaved rounds, 12 GiB budget, deployed flags; `bench/stageB.sh`, logs `bench/results/stageB.log`, `.run-*.out`):

| Readers | Decode (MTP, deployed) | Prefill 4.9k | Prefill 12k |
|---|---:|---:|---:|
| 4 (official, and self-build unchanged) | 43.4 / 42.6 | 727 / 726 | 788 / 786 |
| 6 | 44.7 | 770 | 827 |
| **8** | **44.9** | 782 | 842 |
| 12 | 44.8 | 786 | 845 |
| 16 | 44.2 | 794 | 847 |

- The self-build with 4 readers matches the official build: decode −1.9%, prefill −0.3%, inside the 10% run noise.
- 8 readers against the unchanged self-build: decode **+5.5%**, wall (including MTP drafting) +6.2%, prefill +7–8%. It passes the decode bar (+4%); 16 readers give the best prefill (+9%) but less decode. Against the official build the gain is smaller (decode +3.5%, prefill +7%) because that comparison also carries the 1.9% build difference.
- Fill rate on the 4.9k prefill: 5.2 → 6.3 GB/s at 8 readers.
- Exact mode (`--no-mtp --expert-cache-bias off`, two rounds): all replies are byte-identical across the official build, the self-build, 8 readers and 16 readers; decode +2.1% (8) / +2.9% (16), prefill +7–9%. The deployed mode (MTP and low bias) is not byte-reproducible even between two runs of the official build, because the MTP draft depth follows measured timing. So the identical-output test applies to exact mode only.
- Cost: 150 s to build, a separate checkout about 1.8 GB with the MLX build; the binary carries one change (`SUSHI_FILL_WORKERS`, 9 lines in `src/expert_stream.zig`).
- Adopted: `serve-qwen4-4bpw.sh` uses the self-built binary with `SUSHI_FILL_WORKERS=8` when it exists and reports version 1.9.2, and otherwise the Homebrew sushi. pi smoke test through the script: 8.9 s, correct. `READERS=4` or `SUSHI=/opt/homebrew/bin/sushi` gives the old behavior.

**Not planned:** a read-ahead prefetcher or a new pack layout in sushi (measured gain too small), and a change of engine (sushi is ahead of both Splash and Strata on decode).

