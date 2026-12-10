"""Run the Core ML drafter body on the Neural Engine back to back until SIGTERM; print the latency spread then."""
import signal, sys, time, numpy as np, torch
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from dflash2_coreml import NAMES, example_inputs, load, Body
window, quant, unit = int(sys.argv[1]), sys.argv[2], sys.argv[3]
cfg = Body.__new__(Body); cfg.cfg = dict(hidden=2048, layers=5, kv=2, hd=128, theta=1e7)
feed = {n: t.numpy().astype(np.float16) for n, t in zip(NAMES, example_inputs(cfg, window, torch.float32))}
m = load(window, quant, unit); t = []
def done(*_):
    a = np.array(t[20:]); print(f"ane-loop {unit} w{window} {quant} n={len(a)} median {np.median(a):.2f} ms p75 {np.percentile(a, 75):.2f} p90 {np.percentile(a, 90):.2f} "
          f">20ms {(a > 20).mean():.1%} >100ms {(a > 100).mean():.1%} share of time in >100ms calls {a[a > 100].sum() / a.sum():.1%}", flush=True); sys.exit(0)
signal.signal(signal.SIGTERM, done)
while True:
    s = time.perf_counter(); m.predict(feed); t.append((time.perf_counter() - s) * 1e3)
