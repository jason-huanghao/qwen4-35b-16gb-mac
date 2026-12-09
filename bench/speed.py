"""Speed of a running server: five greedy chat prompts (thinking off) and one long prompt.
usage: python3 speed.py <tag> [port]"""
import json, sys, time, urllib.request

PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 12345
PROMPTS = [
    "解释一下数据库索引的 B+ 树结构，以及为什么它比哈希索引更适合范围查询。",
    "Write a Python class implementing a thread-safe token bucket rate limiter, then explain the design.",
    "Why does bread rise, and what changes if the dough ferments overnight in the fridge?",
    "帮我写一封向房东申请维修暖气的德语邮件，并附上中文翻译。",
    "Write a TypeScript debounce function with cancel and flush, with a short usage example.",
]


def chat(text, max_tokens):
    body = {"messages": [{"role": "user", "content": text}], "temperature": 0, "max_tokens": max_tokens,
            "enable_thinking": False, "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=1800))


tokens = ms = wall = out_tokens = draft = accepted = 0
rates, replies = [], []
for p in PROMPTS:
    start = time.time()
    r = chat(p, 400)
    wall += time.time() - start
    t = r["timings"]
    out_tokens += r["usage"]["completion_tokens"]
    draft += t.get("draft_n", 0)
    accepted += t.get("draft_n_accepted", 0)
    # tokens in the timed interval: equals predicted_n on sushi; Splash leaves its first emission out of the interval
    tokens += t["predicted_per_second"] * t["predicted_ms"] / 1000
    ms += t["predicted_ms"]
    rates.append(t["predicted_per_second"])
    replies.append(r["choices"][0]["message"].get("content") or "")

# A long prompt (about 4k tokens) for prompt-reading speed.
long_prompt = "\n".join(f"Record {i}: sensor {i % 17} reported {(i * 7919) % 1000} units at minute {i}." for i in range(220))
r = chat(long_prompt + "\n\nWhich sensor reported record 100? Answer in one sentence.", 40)
t = r["timings"]
out = {"tag": sys.argv[1], "decode_tok_s": round(tokens / ms * 1000, 2), "tokens": round(tokens),
       "wall_tok_s": round(out_tokens / wall, 2), "draft_accept": round(accepted / draft, 3) if draft else None,
       "per_prompt": [round(x, 1) for x in rates],
       "prompt_n": t.get("prompt_n"), "prompt_tok_s": round(t.get("prompt_per_second", 0), 1)}
print(json.dumps(out, ensure_ascii=False), flush=True)
json.dump({**out, "replies": replies}, open(f"speed-{sys.argv[1]}.json", "w"), ensure_ascii=False, indent=1)
