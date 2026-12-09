"""Prompt-reading speed on a long (~12k-token) unique prompt. usage: python3 prefill.py <tag> [port]"""
import json, sys, time, urllib.request, random

PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 12345
rnd = random.Random(sys.argv[1])
salt = rnd.randrange(10**9)  # unique per tag, so no prefix cache can help
lines = [f"Log {salt}-{i}: worker {i % 23} processed batch {(i * 7919 + salt) % 10007} in {(i * 31) % 997} ms, status {'ok' if i % 7 else 'retry'}."
         for i in range(330)]
body = {"messages": [{"role": "user", "content": "\n".join(lines) + "\n\nWhich worker processed log entry 300? One sentence."}],
        "temperature": 0, "max_tokens": 30, "enable_thinking": False, "chat_template_kwargs": {"enable_thinking": False}}
req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(),
                             {"Content-Type": "application/json"})
r = json.load(urllib.request.urlopen(req, timeout=1800))
t = r["timings"]
print(json.dumps({"tag": sys.argv[1], "prompt_n": t.get("prompt_n"), "prompt_tok_s": round(t.get("prompt_per_second", 0), 1)}), flush=True)
