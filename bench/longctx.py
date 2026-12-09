"""Decode speed at long context: unique prompts of ~2k/8k/16k/24k tokens, then a ~300-token answer.
usage: python3 longctx.py <tag> [port]   (appends one JSON line to results/longctx.jsonl)"""
import json, os, random, sys, time, urllib.request

PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 12345
SIZES = [int(x) for x in os.environ.get("SIZES", "2000 8000 16000 24000").split()]
salt = random.randint(0, 10**6)  # unique prompt per run, so no prefix is reused


def chat(text, max_tokens):
    body = {"messages": [{"role": "user", "content": text}], "temperature": 0, "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=3600))


res = {"tag": sys.argv[1]}
for n in SIZES:
    lines = [f"Log {salt}-{i}: service {i % 23} handled {(i * 7919 + salt) % 1000} requests, "
             f"p95 latency {(i * 31 + salt) % 400} ms, errors {(i * 13) % 7}." for i in range(n // 30)]
    q = ("\n".join(lines) + "\n\nWrite a detailed incident-style report (about 250 words) on which services look "
         "unhealthy and why, citing specific log lines.")
    r = chat(q, 320)
    t = r["timings"]
    res[str(n)] = {"prompt_n": t.get("prompt_n"), "decode": round(t["predicted_per_second"], 1),
                   "out": r["usage"]["completion_tokens"]}
    print(sys.argv[1], n, res[str(n)], flush=True)
open("results/longctx.jsonl", "a").write(json.dumps(res) + "\n")
