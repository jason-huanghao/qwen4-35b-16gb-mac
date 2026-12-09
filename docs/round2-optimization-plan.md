# Qwen4-35B-A3B 4bpw on a 16 GB M6: further optimization plan

Status 2026-12-08. Deployed: sushi 1.9.2, 12 GiB budget, 32k context, MTP, expert-cache-bias low, prefill chunk 2048:
decode 38.7 tok/s, prefill about 665 tok/s on a 4.9k-token prompt, KLD 0.049 against exact 4bpw.

## Results (all four phases done, 2026-12-08)

**No speed setting beat the deployed one without a trade-off.** Flags, speed and fidelity are unchanged. What improved is that the server now starts reliably.

| Phase | Outcome |
|---|---|
| 1. Exact flags | Chunk 4096: prefill +20%, decode −13%. Failed the "decode within −3%" test, so it is an option (`CHUNK=4096`), not the default. Default MTP depth is already best. |
| 2. Lossy routing | Pick-tolerance 0.15 / 0.3: KLD 0.045 / 0.057, decode +2% / +5%. Under the +8% bar, so not adopted. |
| 3. Splash | Decode 27.9 vs 43.4 tok/s (−36%), prefill 1.45–2× faster, tools 6/6, code 5/6. Failed the +25% decode bar. pi still uses sushi. |
| 5. Round 3 (2026-12-09) | Strata verified (its tricks +2–4%, wide prompt chunks +83% prefill that sushi already has), nanoattention checked (needs all weights in RAM), stage A flags (nothing), **stage B: 8 SSD readers in a self-built sushi, decode +5.5%, prefill +7%, identical exact-mode output. Adopted** (`PLAN-ROUND3.md`). |
| 4. Upstream | Draft in `UPSTREAM-REQUEST-DRAFT.md`. Not posted. |
| Found on the way | The 12 GiB load can be refused, depending on free memory. The serve script now steps down: 12 → 11.5 (−3%) → 11 GiB (−13%). |

The estimates below were written before these runs. Where they differ from this table, the table is right.

## What Splash and Strata do that this setup does not

- Splash (incoai/splash) is an Apple-silicon engine. It uses:
  - a trained DFlash2 draft model, with verify widths chosen by cost;
  - read-ahead of the next block's likely experts while the GPU works;
  - 32 SSD readers with whole-page F_NOCACHE reads;
  - ARC replacement in the expert cache, so a prompt's experts are evicted first;
  - compute on resident experts that overlaps the miss reads;
  - Neural Engine prefill, for dense models only;
  - int8 activations, which it leaves off for Qwen4 because they give no prefill gain and the largest KL.

  It lists Qwen4-35B-A3B with SSD-streamed experts and PLE. Its docs say 24 GB Macs and up, but it ran a streamed 35B-A3B on a 16 GB M4.
- Strata (niko1221/strata) is a CUDA/HIP/Metal engine. It uses:
  - a GPU expert cache with the rest computed on the CPU;
  - read-ahead of the next layer's experts on a streaming Mac;
  - an "experts' copy" file in which each expert's three matrices sit together, so the SSD reads an expert in one request (+17% decode and +30% prompt on a 32 GB M4);
  - wider prompt chunks on streaming Macs (700 → 1,100 tok/s going from 1024 to 4096);
  - a cost-aware MTP window (+2–5%).

  Correction: an earlier version of this plan said Strata's Qwen4-35B-A3B path is CUDA/HIP only. That was wrong. Its README says every Qwen4-35B-A3B pack (Compact 11.49 GB, Balanced 22.64 GB, Ultra 28.08 GB) starts on a Mac with 16 GiB. The Metal exclusions in its docs cover DFlash2 and some other builds for this model, not the model itself. It has not been tried on this Mac; a trial needs another install and download.

## Optimizations and estimated effect

Unless noted, the estimates are against the deployed configuration. "Measured" means measured on this Mac.

### A. Available now in sushi 1.9.2 (flags)

| # | Change | Decode | Prefill | Quality | Basis |
|---|---|---|---|---|---|
| A1 | Prefill chunk 4096 instead of 2048 | 0 to −3% | **+15–20%** | exact | measured +17% (641 → 753 tok/s, 10 GiB, 16k) |
| A2 | Prefill chunk 8192 | 0 to −5% | +5–15% over 4096 | exact | Strata's streaming table; does not fit at 10 GiB/16k, to test at 12 GiB |
| A3 | Enough free RAM for the 12 GiB budget (close browsers, clear swap) | **+10–13%** vs 10 GiB | ~0 | exact | measured 37.7 → 42.4. Today the 12 GiB load is refused (7.9 GB free, 3 GB swap) |
| A4 | Pin the MTP draft depth | −7% at cap 3; others pending | 0 | exact | measured 33.7 vs 36.1 (adaptive default) |
| A5 | expert-cache-bias medium instead of low | **+13–16%** | 0 | KLD 0.049 → 0.088 (exact 3bpw: 0.112) | measured |
| A6 | expert-pick-tolerance 0.15–0.3 | 0 to +10% | 0 | lossy, unmeasured | needs KLD |
| A7 | --max-mtp-ctx (no MTP past N tokens) | 0 to +10%, only for long contexts | 0 | exact | verify rows cost more at long context |
| — | --ssd-prefetch | not available | — | — | sushi refuses it: "no expert prefetcher" for qwen4_moe |
| — | --drop-expert | not available | — | — | the pack has no expert_usage.json |

### B. Engine techniques not in sushi 1.9.2 for this model

| # | Technique (source) | Decode | Prefill | Quality | Why |
|---|---|---|---|---|---|
| B1 | Next-layer expert read-ahead (both) | +5–20% | +20–40% | exact | fills are 12–34% of decode wall time; prefill is SSD-bound |
| B2 | More SSD readers, page-aligned reads (Splash) | +5–15% | +20–50% | exact | fills run 4.2–4.5 GB/s with ~3.4 reads in flight; at that read size the SSD gives 6.9–7.1 GB/s with 8–16 readers (measured) |
| B3 | One read per expert, contiguous layout (Strata) | 0–5% | 0–10% | exact | reads average about 0.24 MB (measured); the SSD still reaches 7 GB/s at that size with enough readers |
| B4 | ARC cache replacement (Splash) | +3–10% after long prompts | 0 | exact | stops a prompt from evicting the decode working set |
| B5 | DFlash2 draft model (Splash; RadixArk drafter 0.79 GB) | 0 to +40% here (1.5–2.5× on Macs that hold every expert) | −3% | exact | wider verify windows route more experts, and the drafter takes cache memory |
| B6 | Overlap resident-expert compute with miss reads (Splash) | +5–10% | +5–10% | exact | unknown whether sushi already does this |
| — | Neural Engine prefill, int8 activations | 0 | 0 | — | dense models only / no gain for Qwen4 (Splash's own data) |

Combined, my rough estimates:
- **Sushi flags, exact:** prefill +20–35% and decode +10–13% (once 12 GiB loads again).
- **Lossy bias medium:** a further +13% decode.
- **A Splash-class engine:** perhaps 1.3–2× decode and 1.3–1.6× prefill. This is unverified on 16 GB.

## Plan

**Phase 0: memory (user).** Quit browsers and other large apps before testing and before serving. Swap is at 3 GB, so a reboot is the cleanest reset. After a reboot, re-run `sudo sysctl iogpu.wired_limit_mb=12288`.

**Phase 1: sushi, exact flags (~1 h, no downloads).**
- Each configuration at 12 GiB, run twice and interleaved to measure noise: `speed.py` (decode plus a 4.9k prompt) and `prefill.py` (a unique ~11k prompt).
- Configurations:
  - P1: 32k context, chunk 2048 (re-baseline)
  - P2: 24k context, chunk 4096
  - P3: 16k context, chunk 4096
  - P4: 16k context, chunk 8192
- Adopt a configuration if prefill is ≥ +10% and decode is within −3%. pi's settings need 32k, so the likely outcome is two profiles: agent (32k) and fast-read (16k/24k).

**Phase 2: lossy routing (~1.5 h).**
- KLD against the exact 4bpw teacher for expert-pick-tolerance 0.15 and 0.3, plus speed runs.
- Adopt a setting only if KLD ≤ 0.06 and decode is ≥ +8% over bias low.
- Confirm with the tools and code part of the quality suite (the math tasks hit the token cap, so they don't discriminate).

**Phase 3: Splash trial (needs approval).**
- Install `incoai/tap/splash` with Homebrew.
- Download `unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M` (23.7 GB + 11.5 GB PLE table) and its DFlash2 draft (about 0.8 GB), about 36 GB in all. 230 GB is free.
- Serve with `--max-memory 11G --max-context 32K`.
- Run the same speed scripts over the OpenAI API, with client-side timing as well, and the same quality suite.
- Go/no-go: decode ≥ +25% and the same suite score. If it wins, re-point pi's models.json to Splash's port; it ships a `splash pi` launcher as well.

**Phase 4: upstream (needs approval to post).** Ask sushi for:
- an expert prefetcher for qwen4_moe;
- more fill workers;
- Qwen4 DFlash2 drafter support.

  Together these could bring B1, B2 and B5 to the current stack.

## Raw status of the first rounds

- Round 3 (12 GiB): the baseline was refused for lack of RAM (7.9 GB free), and every `--ssd-prefetch` run was refused as unsupported.
- Round 4 (10 GiB, 16k, under 3 GB of swap pressure):

  | Configuration | Decode | Prefill (4.9k prompt) |
  |---|---|---|
  | c2k (chunk 2048) | 36.1 | 641 |
  | c4k (chunk 4096) | 39.5 | 753 |
  | c8k (chunk 8192) | did not fit | — |
  | d3 (MTP cap 3) | 33.7 | 612 |
  | d2 (MTP cap 2) | 35.9 | 635 |
  | d4m2 (MTP min 2, max 4) | 33.8 | 645 |
