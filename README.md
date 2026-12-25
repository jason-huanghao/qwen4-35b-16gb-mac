# A 35B model on a 16 GB Mac: Qwen4-35B-A3B 4bpw at ~50 tok/s

Run **Qwen4-35B-A3B** (a 35B mixture-of-experts model, ~3B active per token) at its **4-bit** quality on a **16 GB Apple Silicon Mac**, as an everyday local model for chat and for coding agents such as [pi](https://github.com/earendil-works/pi).

The 4bpw pack is meant for 32 GB+ Macs. Here it runs with [sushi](https://github.com/beamivalice/sushi) by keeping about 12 GiB in RAM and **streaming the remaining experts from the SSD**, with the model's own **MTP** head for speculative decoding and a small **expert-cache bias**. Everything below was measured on one Mac (Apple M6, 16 GB, SSD ~7.1 GB/s) with the scripts in `bench/`.

| | Result |
|---|---|
| Decode | **39–47 tok/s** at 32k context depending on the benchmark and sushi build (see below); **46–54 tok/s** with sushi `main` on its MLX engine (the default since round 7); 31–37 tok/s inside a pi agent session (measured with 1.9.2) |
| Prompt reading (prefill) | ~780–870 tok/s, up to ~1,100 with `CHUNK=4096`; repeated agent prefixes are reused from a 512 MB RAM cache (the SSD prefix tier is off to spare the SSD) |
| RAM | 11 GiB budget on the MLX engine (12 on Sushi Cooler); the other ~45 GiB of the pack stay on the SSD |
| Fidelity | KLD 0.049 against exact 4bpw, better than the exact 3bpw pack (0.112) |
| Starting point | 18.9 tok/s with SSD streaming alone; 42.4 on the same benchmark after tuning (16k context): **2.2× faster**, before the 8-reader change |

Upstream contribution from this work: **8 SSD readers for streamed experts in sushi**, [merged](https://github.com/beamivalice/sushi/pull/763) into sushi `main` on 2026-12-09 (details in [Upstream PR](#upstream-pr-more-ssd-readers-in-sushi)).

## Deploy it with your AI agent

Paste this into a coding agent that can run commands on your Mac (Claude Code, Codex, Cursor, pi, …):

```text
Deploy the local LLM from https://github.com/jason-huanghao/qwen4-35b-16gb-mac on this Mac by following its README.
1. Check first and stop to tell me if any fails: Apple Silicon chip, 16 GB RAM or more, at least 70 GB free disk, Homebrew installed.
2. Install sushi with Homebrew (version 1.9.2 or newer) and clone the repo. Tell me the size before you download the
   model beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw (about 57 GiB) with `sushi pull`.
3. Do not run sudo or type my password. Ask me to run `sudo sysctl iogpu.wired_limit_mb=12288` myself in a terminal
   (it resets at every reboot); if I decline, serve with BUDGET=10 CTX=16384 instead.
4. Start ./scripts/serve-qwen4-4bpw.sh in the background and wait for "Model ready". If the load is refused for lack of
   memory, list the apps using the most memory and ask me to quit them, then retry.
5. Verify: `curl http://127.0.0.1:12345/v1/models`, then one short chat request; report the decode speed.
6. Tell me how to point pi or another OpenAI-compatible client at it (README section "Use it from pi").
Optional: if `sushi --version` is older than 1.9.3, offer to run ./scripts/build-sushi-main.sh (about 5 minutes,
needs Xcode with its Metal toolchain): it builds a newer sushi that decodes about 6–10% faster here.
```

中文版（发给你的 AI 编程助手即可）：

```text
请按照 https://github.com/jason-huanghao/qwen4-35b-16gb-mac 的 README，在这台 Mac 上部署本地大模型：
1. 先检查：Apple Silicon 芯片、内存 16GB 及以上、可用磁盘至少 70GB、已装 Homebrew。有任何一项不满足，先停下来告诉我。
2. 用 Homebrew 安装 sushi（1.9.2 及以上），克隆仓库。下载模型 beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw（约 57GiB，
   用 `sushi pull`）之前先告诉我大小。
3. 不要执行 sudo，也不要替我输入密码。请让我自己在终端运行 `sudo sysctl iogpu.wired_limit_mb=12288`（每次重启后失效）；
   如果我不想运行，就改用 BUDGET=10 CTX=16384 启动。
4. 在后台运行 ./scripts/serve-qwen4-4bpw.sh，等到出现 "Model ready"。如果因为内存不够加载失败，列出最占内存的应用，
   请我关掉后再试。
5. 验证：`curl http://127.0.0.1:12345/v1/models`，再发一条简短对话，告诉我解码速度。
6. 告诉我怎么在 pi 或其他 OpenAI 兼容客户端里接入（README 的 "Use it from pi" 一节）。
可选：如果 `sushi --version` 低于 1.9.3，问我要不要运行 ./scripts/build-sushi-main.sh（约 5 分钟，需要完整的
Xcode 和 Metal toolchain）：它会编译更新的 sushi，在作者的机器上解码快约 6–10%。
```

## How it got from 18.9 to ~50 tok/s

| Step | Decode tok/s | What it does |
|---|---:|---|
| SSD streaming, 10 GiB, exact | 18.9 | experts that don't fit in RAM are read from the SSD when routed |
| + MTP speculative decoding | 28.1 | the checkpoint's own draft head proposes tokens; output identical to exact |
| + expert-cache bias `low` | 37.7 | the router slightly prefers experts already in RAM (KLD 0.049) |
| + 12 GiB budget | 42.4 | more experts cached (16k context) |
| 32k context, prefill chunk 2048 (deployed) | 38.7 | chunk size keeps 32k context fitting next to the 12 GiB budget |
| + 8 SSD readers instead of 4 | +5.5% | the SSD needs 8+ parallel reads at sushi's ~0.24 MB read size; prefill +7%, output byte-identical |
| + sushi `main` (1.9.3-dev2, has the merged 8-reader PR) | +6.3% | newer Qwen4 kernels; prefill +2–3%, same tool and code scores |
| + sushi's MLX engine (`--qwen-mlx-engine`), 11 GiB | +5–17% | instead of Sushi Cooler at 12 GiB: KLD 0.055 → 0.044, 1 GiB less RAM, prefill −4–6% ([round 7](docs/round7-drafters-and-engine.md)) |

The rows down to 38.7 come from one matrix of five 400-token generations. Later rounds used longer generations, on which the deployed setup runs at 43.4 tok/s with the official build, 44.9 with 8 readers, and **47.1** with sushi `main` (a later session, where the 8-reader build measured 44.3); compare rows only within one benchmark.

What was tried and **not** adopted (details in `docs/`):

| Idea | Measured | Why not |
|---|---|---|
| Bias `medium` | +13–16% decode | KLD 0.088, too lossy for an everyday model |
| Prefill chunk 4096 | 1.9.2: prefill +20%, decode −13%; sushi `main`: prefill +15–28%, decode −4% | kept as an option (`CHUNK=4096`); misses the −3% decode bar |
| Metal 4 backend (sushi `main`) | same speed as Metal 3 | on by default where supported; nothing to set |
| Expert pick-tolerance 0.15 / 0.3 | +2% / +5% | under the bar for a lossy change |
| MTP off past a context length (`--max-mtp-ctx`) | MTP is +11–36% faster at every length up to 30k tokens (MTP 37–46, off 32–35 tok/s) | it never loses, so no ceiling |
| Budget 11.5 to avoid swap | no swap at 12 either: a full benchmark run wrote 7–18 MiB to disk at 12 GiB; decode −6 to −13% at 11.5 | keep 12 |
| Expert read-ahead for Qwen4, written in a sushi fork (predict layer l+2's experts from layer l, read them in the background) | unmetered −7%; metered, one guess per row +0.6% (noise); no gain at a 9 GiB budget either | only ~22% of guessed experts get used, so the wrong reads cost what the right ones save |
| sushi's deferred expert verify | 0% (34.1 vs 34.3 tok/s without MTP) | decode here is GPU-bound |
| DFlash2 draft model ([RadixArk](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2)), loaded through a sushi fork that adds causal blocks | math +6%, chat −19% against MTP | verifying 8 draft tokens costs 2.5× a decode step here, because every row routes ~8 more experts ([round 7](docs/round7-drafters-and-engine.md)) |
| Longer MTP drafts (3–6 tokens) | −11% to −39% per token against 2 | MTP gets its 1st draft right ~95% of the time, its 3rd only ~30% |
| Drafter on the Neural Engine (Core ML) | built, measured | its body takes 4.1 ms on the ANE against 2.9 ms on sushi's GPU path, and about 1 in 6 ANE calls stalls for ~480 ms while the GPU decodes |
| [DMTP](https://arxiv.org/abs/2611.37561) (MTP's first token + a block drafter) | estimated: math +25%, code even, chat −30% | a checkpoint exists ([Piggy12/Qwen4-35B-A3B-dmtp](https://huggingface.co/Piggy12/Qwen4-35B-A3B-dmtp)) but needs a new drafter in sushi; its short chat drafts (2.6 tokens per verify) lose to MTP |
| Looped reasoning (2 passes) | same score on 20 tasks, 29% slower | off |
| [Splash](https://github.com/incoai/splash) engine (GGUF Q4_K_M + DFlash2) | prefill 1.5–2×, decode −36% | sushi wins for agent work, where answers dominate |
| [Strata](https://github.com/niko1221/strata) engine, built and run | read-ahead +2–3%, one-read-per-expert file +4% | sushi is ahead on decode and prefill like-for-like |
| [nanoattention](https://github.com/justrach/nanoattention) | — | needs the whole model resident (48 GB+ RAM); its prefix-cache and n-gram-draft ideas are already in sushi |

The lesson: on a 16 GB Mac the speed comes from the **expert-cache hit rate** (RAM budget, cache-aware routing) and from **speculative decoding**, not from the engine's I/O tricks. SSD fills are only about 14% of decode time with sushi `main` (5.4 of 39.6 ms per step); the rest is GPU work. sushi has no expert read-ahead for Qwen4 yet; a perfect one would add at most ~16% to decode, and prefill already reads at 5.9 GB/s against the SSD's ~7 GB/s. A read-ahead built and measured on this Mac gained nothing (table above). The same cost explains why longer speculative drafts don't pay: each extra draft token is another row whose experts must be in RAM or read.

## Quick start

```bash
# 1. engine and model (57 GiB download)
brew install beamivalice/tap/sushi                  # 1.9.2 or newer
sushi pull beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw

# 2. let the GPU wire 12 GiB (resets at every reboot)
sudo sysctl iogpu.wired_limit_mb=12288

# 3. serve (quit browsers and other large apps first)
git clone https://github.com/jason-huanghao/qwen4-35b-16gb-mac && cd qwen4-35b-16gb-mac
./scripts/serve-qwen4-4bpw.sh                       # OpenAI-compatible API on 127.0.0.1:12345
```

Optional, the fastest build: `./scripts/build-sushi-main.sh` builds sushi `main` at the measured commit (59c28a5, 1.9.3-dev2) into `~/src/sushi-main`, and the serve script then prefers it. It has the 8 SSD readers from the merged PR plus newer Qwen4 kernels: about +6% decode and +2–3% prefill over 1.9.2 with 8 readers. Once Homebrew ships sushi 1.9.3, `brew upgrade sushi` should give the same. The older route, `./scripts/build-sushi-8readers.sh`, builds 1.9.2 with one 9-line patch (`patches/`) so the reader count can be set.

The serve script steps the budget down until a load fits, because sushi refuses a load that doesn't fit the RAM free at that moment: 11, 10.5, then 10 GiB on the MLX engine (sushi 1.9.3+), or 12, 11.5, then 11 on Sushi Cooler (sushi 1.9.2, or `ENGINE=cooler`). It picks the newest sushi it finds and prints which sushi and engine it uses. Overrides: `ENGINE`, `BUDGET`, `CTX`, `CHUNK`, `BIAS`, `PORT`, `READERS`, `SUSHI`, `MAIN`, `FAST`, `PREFIX_MEM`.

**No SSD writes for the prompt cache.** By default sushi saves every new prompt prefix to `~/.sushi/kv-cache` on the SSD (up to 20 GB), so an agent session keeps rewriting the disk. The script passes `--prefix-cache-disk 0` and keeps prefixes in RAM instead (`--prefix-cache-mem 512MB`, `PREFIX_MEM` to change). A 23k-token conversation took 510 MB (267 MB of it the fixed model state), so 512 MB holds one up to about 23k tokens; a longer one is read again (about 27 s at 23k). Measured: a repeated 5.8k-token agent prompt drops from 8.3 s to 1.4 s, and three requests wrote 4 MiB to disk in total. Model weights are only read from the SSD, which does not wear it. A 1 GB RAM cap pushed about 600 MiB into swap, which is SSD writing again, so 512 MB is the default. If you used an earlier version of this script, `rm -rf ~/.sushi/kv-cache` frees the space.

**sushi 2.0** removed the MLX engine and refuses `--qwen-mlx-engine`. The serve script asks the installed sushi whether it still has that engine, and uses Sushi Cooler at 12 GiB when it doesn't. The numbers in this README were measured before 2.0.

The flags it runs with sushi 1.9.3 up to 1.x (on 1.9.2 and on 2.0: `--memory-budget-gb 12` and no `--qwen-mlx-engine`):

```bash
sushi serve --model ~/.sushi/models/beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw --port 12345 \
  --memory-budget-gb 11 --qwen-mlx-engine --ctx-size 32768 --kv-quant 8 --qwen-gdn 16 --mtp-head-kv-quant \
  --mtp --expert-cache-bias low --prefill-chunk-max 2048 --prefix-cache-disk 0 --prefix-cache-mem 512MB
```

| Flag | Why |
|---|---|
| `--memory-budget-gb 11` | total RAM cap; experts that don't fit stay on the SSD (12 does not fit on the MLX engine) |
| `--qwen-mlx-engine` | sushi's MLX engine instead of Sushi Cooler: decode +5–17% and KLD 0.044 on sushi 1.9.3+ (+4% on 1.9.2) |
| `--mtp` | native MTP head: +49% decode, output identical to exact |
| `--expert-cache-bias low` | prefer experts already in RAM: +34% on top of MTP, KLD 0.049 |
| `--ctx-size 32768 --kv-quant 8` | 8-bit KV cache, enough context for agent work |
| `--qwen-gdn 16 --mtp-head-kv-quant` | memory trims that leave more room for experts |
| `--prefill-chunk-max 2048` | without it 32k context does not fit next to a 12 GiB expert budget |

`config/sushi-model-settings.json` holds the same values for `~/.sushi/model-settings.json` (replace `<you>`), so the built-in web UI at `http://127.0.0.1:12345/chat` uses them too. It is set for sushi 1.9.3 up to 1.x (`qwen_cooler: false`, 11 GiB); on 1.9.2 and on 2.0, which dropped that setting, remove `qwen_cooler` and set `memory_budget_gb` to 12.

## Use it from pi or any OpenAI-compatible agent

Copy `config/models.json` and `config/settings.json` to `~/.pi/agent/`, then run `pi` in a project. Notes:
- Sampling 0.6 / 0.95 / top-k 20: the server defaults to greedy, which is a poor fit for a thinking model.
- Thinking level `low` by default (caps thinking at ~2k tokens); `/thinking medium` for harder tasks.
- Compaction reserve 8192 so a 32k window isn't compacted at half full.
- A pi smoke test (write `fib.py`, run it, report) finishes in about 9 s; on the second request 4439 of 4533 prompt tokens come from the prefix cache (in RAM).

Any other client: base URL `http://127.0.0.1:12345/v1`, model `beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw`, any API key, `reasoning_effort` `low`/`medium`/`xhigh`. One request at a time.

## Measurements

All speeds: 32k context, 12 GiB budget, medians of 3 interleaved rounds unless noted; run-to-run noise is about 10%.

**sushi `main` against 1.9.2 with 8 readers** (`bench/stageC.sh`, deployed flags, raw output in `bench/results/stageC/`):

| Build | Decode tok/s | Prefill 4.9k tok/s | Prefill 12k tok/s |
|---|---:|---:|---:|
| 1.9.2 + 8 readers | 44.3 | 784 | 842 |
| **`main` 59c28a5** (Metal 4) | **47.1** | 802 | 866 |
| `main`, `SUSHI_METAL4=0` | 47.2 | 802 | 858 |
| `main`, prefill chunk 4096 (2 rounds) | 45.7 | 926 | 1106 |

Quality (`bench/kldC.sh`, `bench/qualityC.sh`): the tool and code suite scores the same on both builds (tools 12/12, code 7/12 over two interleaved rounds each), and `main` had no reply cut off at the token cap. The output is not byte-identical: `main`'s kernels shift the logits slightly, so exact mode (no MTP, exact routing) scores KLD 0.031 against the 1.9.2 exact teacher, mostly on prose (0.05) rather than code (0.01). In the deployed mode that adds 0.006 to the cache-bias cost (table below).

**SSD readers** (`bench/stageB.sh`, raw output in `bench/results/stageB-runs/`):

| Readers | Decode tok/s | Prefill 4.9k tok/s | Prefill 12k tok/s |
|---|---:|---:|---:|
| 4 (official 1.9.2) | 43.4 | 727 | 788 |
| 4 (same source, self-built) | 42.6 | 726 | 786 |
| 6 | 44.7 | 770 | 827 |
| **8** | **44.9** | 782 | 842 |
| 12 | 44.8 | 786 | 845 |
| 16 | 44.2 | 794 | 847 |

In exact mode (`--no-mtp --expert-cache-bias off`) every reply was byte-identical across the official build, the self-build, 8 and 16 readers. The fill rate on a 4.9k prompt went from 5.2 to 6.3 GB/s.

**Fidelity** (KL divergence against exact 4bpw, 4 prompts × 384 tokens, `bench/kld.sh`):

| Setting | Mean KLD | Top-1 agreement |
|---|---:|---:|
| exact 4bpw | 0 | 100% |
| bias low (deployed, 1.9.2) | 0.049 | 93.7% |
| bias low, sushi `main` | 0.055 | 93.0% |
| exact, sushi `main` | 0.031 | 94.5% |
| bias medium | 0.088 | 91.1% |
| exact 3bpw pack | 0.112 | 90.5% |

**Task check** (temperature 0.6, `bench/quality.py`): 6/6 tool calls, 4/6 sandboxed code tasks; the math items mostly hit the token cap in every setting, so they don't separate settings.

**SSD ceiling** (`bench/ssdbench.py`, uncached random reads): ~7.1 GB/s with 8–16 readers; at sushi's ~0.24 MB reads, 4 readers reach only 6.3 GB/s.

## Upstream PR: more SSD readers in sushi

The reader-count finding went upstream as a pull request to sushi `main`, [beamivalice/sushi#763](https://github.com/beamivalice/sushi/pull/763), merged on 2026-12-09. Following sushi's contribution rules it uses no new flag or environment variable: the serving fill pool's default goes from 4 to 8 readers, the memory bill grows by the four extra 64 MiB bounce buffers (on this pack every read goes through them), a new unit test checks that the bill covers both pools, and the tests that pin cache-slot counts move by one slot.

Measured with sushi's own `tests/bench.sh --rungs 4k,8k`, deployed flags, arms A B B A (A = `main` 931b63c, B = the PR), means of two runs:

| Cell | main | PR | Change |
|---|---:|---:|---:|
| Prefill, code 4k / 8k | 677 / 640 | 715 / 695 | +5.6% / +8.7% |
| Prefill, prose 4k / 8k | 747 / 764 | 806 / 810 | +7.8% / +6.0% |
| Decode, code 4k / 8k | 47.6 / 53.3 | 49.6 / 53.7 | +4.1% / +0.8% |
| Decode, prose 4k / 8k | 43.8 / 50.2 | 40.4 / 47.2 | within noise (main alone spans 43.8–56.6) |

The bigger bill costs 4 cache slots per layer (98 instead of 102), which takes back most of the decode gain the unbilled 1.9.2 patch showed; the prefill gain stays. Exact greedy replies (no MTP, exact routing) are byte-identical between the two builds. Raw reports: `bench/results/upstream-pr/`.

## Upstream PR: grouped prompt reading for Qwen4 (draft)

Splash reads long prompts in groups of chunks, so each layer's experts are read from the SSD once per group. sushi did this only for DeepSeek. [beamivalice/sushi#1501](https://github.com/beamivalice/sushi/pull/1501), still a draft, adds it for Qwen4 with MTP on. On an **M5 Max with 64 GB** and a 12 GiB budget, not the 16 GB M6 above, sushi's own benchmark reads 16k and 32k prompts 27–36% faster, with decode unchanged. It is not in any sushi release and has not been measured on a 16 GB Mac. Details: [round 8](docs/round8-grouped-prefill.md).

## Repository layout

| Path | What |
|---|---|
| `scripts/serve-qwen4-4bpw.sh` | serve with engine choice and budget fallback (MLX 11 → 10.5 → 10 GiB, Cooler 12 → 11.5 → 11) |
| `scripts/build-sushi-main.sh` | build sushi `main` at the measured commit (fastest; no patch) |
| `scripts/build-sushi-8readers.sh`, `patches/` | build sushi 1.9.2 with a settable SSD reader count |
| `config/` | pi `models.json` / `settings.json`, sushi `model-settings.json` |
| `bench/` | speed, prefill, KLD, quality and SSD scripts; `withserver.sh` boots a server around a client command |
| `bench/results/` | logs and JSON behind every number here |
| `ane/` | round 7 Core ML port of the DFlash2 drafter body for the Neural Engine (convert, parity, timing) |
| `docs/` | round 2 (flags, Splash), round 3 (Strata, nanoattention, SSD readers), round 7 (DFlash2, DMTP, Neural Engine, MLX engine) and round 8 (grouped prompt reading) write-ups |

## Caveats

- One machine. Expect different numbers on other chips, SSDs and RAM sizes; the reader-count gain should be largest on slower SSDs with small expert caches.
- Free RAM matters: close large apps before serving. Don't use `--skip-mem-preflight`.
- After a reboot, re-run the `sysctl` line or use `BUDGET=10 CTX=16384` (about 11% slower).
- The quality suite is one sample per task (20 tasks); small differences are noise.

## Credits

[sushi](https://github.com/beamivalice/sushi) (MIT/Apache-2.0) does the heavy lifting; this repo adds settings, measurements and a small patch. Model: Qwen4-35B-A3B, pack `beamster/Qwen4-35B-A3B-Sushi-STQ-4bpw`. Also tested: Splash, Strata, nanoattention. Built with help from an AI coding agent (Claude Code); all numbers come from runs on the machine above.

License: MIT (scripts and docs in this repo). The patch in `patches/` modifies sushi and is under sushi's license.
