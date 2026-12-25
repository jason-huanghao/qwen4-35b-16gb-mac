# Round 8: grouped prompt reading, from Splash to sushi

The question: what does [Splash](https://github.com/incoai/splash) still do that sushi doesn't, and can this setup use it?

Short answer: Splash reads a long prompt layer by layer in groups of chunks, so each layer's experts come off the SSD once
per group. sushi did that only for DeepSeek. Ported to Qwen4, it reads prompts of 16k tokens and more 27–36% faster on an
M5 Max and leaves decode where it was. It is a draft pull request,
[beamivalice/sushi#1501](https://github.com/beamivalice/sushi/pull/1501), and not in any sushi release yet.

**These numbers are not from the 16 GB M6 of the other rounds.** They come from an M5 Max with 64 GB, macOS 27.2, with
sushi's budget set to 11 or 12 GiB, on the pack `Qwen4-35B-A3B-Uncensored-Sushi-STQ-4bpw`. Compare them only with each other.

## 1. What Splash does differently (from reading its code)

| Splash | sushi, Qwen4 | Outcome |
|---|---|---|
| Groups prompt chunks per layer; one expert read per group | one read per chunk | ported, section 2 |
| Can read some experts straight into place | every expert goes through a bounce buffer | not tried |

## 2. Grouped reading in sushi

Up to 4 chunks pass each layer together. MTP's prompt history and the restore points inside a group are captured as the
group runs, so it works with MTP on and keeps prefix reuse. The group narrows when memory is short.

sushi's own `tests/bench.sh --rungs 4k,16k,32k --tokens 128`, `--memory-budget-gb 12 --ctx-size 40960`, one run per build,
no fan control, tok/s (`bench/results/round8/`):

| Cell | main 0fffc249a | grouped | Change |
|---|---:|---:|---:|
| Prefill, code 4k / 16k / 32k | 1290 / 1526 / 1471 | 1308 / 2070 / 1994 | +1% / +36% / +36% |
| Prefill, prose 4k / 16k / 32k | 1421 / 1818 / 1834 | 1403 / 2302 / 2335 | −1% / +27% / +27% |
| Decode, code | 46.7 / 43.2 / 41.8 | 46.5 / 43.1 / 41.6 | same |
| Decode, prose | 57.4 / 62.2 / 66.6 | 56.6 / 61.3 / 66.5 | same |

At 4k there is nothing to group here, because sushi chose 4096-token chunks. With this repo's `--prefill-chunk-max 2048`
an earlier build of the change gave more, over two rounds in swapped order: 4.9k prompts 972 → 1177 tok/s (+21%), 12k
prompts 1157 → 1773 (+53%), decode unchanged.

- **Output:** a test compares a group's internal state with the same chunks read one by one, byte for byte. With bias off,
  greedy replies at 5.7k and 15.7k tokens were the same text. With bias `low` replies can differ, because they depend on
  which experts are in RAM.
- **Memory:** sushi's buffer pool peaked 168 MB higher; the total peak and the cache slots did not change.
- **Cost:** a group is one longer step (about 3 s in this setup), so cancelling a request can take a little longer.

## 3. Settings checked on sushi 1.11.2, and left alone

tok/s, same M5 Max; separate sessions, so treat small gaps as noise:

| Setting | Decode | Prefill 4.9k | Prefill 12k |
|---|---:|---:|---:|
| MLX engine, 11 GiB (default here) | 73–75 | ~870 | ~630 |
| Sushi Cooler, 11 GiB | 67–70 | ~850 | 1010–1036 |
| Sushi Cooler, 12 GiB | 76–78 | ~947 | not measured |
| Sushi Cooler, 12 GiB, chunk 4096 | 55 | ~1000 | 1518–1547 |

- **Engine:** on this Mac Cooler at 12 GiB matches MLX at 11 GiB on decode and reads long prompts much faster. The M6 has a
  slower GPU and less free RAM, so the default stays until it is measured there.
- **Draft length:** capping MTP at 1 token gave 67–68 tok/s and at 2 gave 75–76.5, against 75–78 for sushi's own planner.
  No cap.
- **Chunk 4096:** still an option, not the default. It costs cache slots (61 against 100), and decode with them.

## 4. Not done

- Nothing here was measured on a 16 GB Mac.
- The raw logs of section 3, and of the 2048-chunk runs in section 2, were in a temporary folder that was cleared. Only the
  figures survive.
