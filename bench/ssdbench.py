"""Uncached (F_NOCACHE) random-read bandwidth of the SSD, over the model's own layer files.
Read-only. usage: python3 ssdbench.py <model-dir>"""
import fcntl, mmap, os, random, sys, threading, time
from pathlib import Path

F_NOCACHE = 48
PAGE = 16384
files = sorted(Path(sys.argv[1]).glob("layer-*.safetensors"))
fds = []
for f in files:
    fd = os.open(f, os.O_RDONLY)
    fcntl.fcntl(fd, F_NOCACHE, 1)
    fds.append((fd, f.stat().st_size))


def run(block, threads, seconds=2.0):
    total = [0] * threads
    stop = time.monotonic() + seconds

    def worker(i):
        buf = mmap.mmap(-1, block)
        rng = random.Random(i + block + threads * 7919)
        while time.monotonic() < stop:
            fd, size = rng.choice(fds)
            off = rng.randrange(0, (size - block) // PAGE) * PAGE
            total[i] += os.preadv(fd, [buf], off)

    ts = [threading.Thread(target=worker, args=(i,)) for i in range(threads)]
    start = time.monotonic()
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return sum(total) / (time.monotonic() - start) / 1e9


widths = [1, 2, 4, 8, 16, 32]
print("GB/s   threads:", " ".join(f"{w:>6}" for w in widths))
for block in (128 << 10, 512 << 10, 1536 << 10, 8 << 20):
    print(f"{block >> 10:>6} KiB     ", " ".join(f"{run(block, w):6.2f}" for w in widths), flush=True)
