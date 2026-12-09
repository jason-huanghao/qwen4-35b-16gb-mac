"""Median decode and prefill rates per configuration from a withserver.sh matrix log.
usage: python3 summarize.py <log>   (tags are <config><round digit>)"""
import json, re, statistics, sys
from collections import defaultdict

rows = defaultdict(lambda: defaultdict(list))
for line in open(sys.argv[1]):
    if line.startswith("{"):
        d = json.loads(line)
        cfg = re.sub(r"\d$", "", d["tag"])
        if "decode_tok_s" in d:
            rows[cfg]["decode"].append(d["decode_tok_s"])
            rows[cfg]["wall"].append(d.get("wall_tok_s") or 0)
            rows[cfg]["pre5k"].append(d["prompt_tok_s"])
        else:
            rows[cfg]["pre12k"].append(d["prompt_tok_s"])
print(f"{'config':10} {'n':>2} {'decode':>7} {'wall':>6} {'pre4.9k':>8} {'pre12k':>7}")
for cfg, r in rows.items():
    med = lambda k: statistics.median(r[k]) if r[k] else float("nan")
    print(f"{cfg:10} {len(r['decode']):>2} {med('decode'):7.1f} {med('wall'):6.1f} {med('pre5k'):8.0f} {med('pre12k'):7.0f}   decode runs {r['decode']}")
