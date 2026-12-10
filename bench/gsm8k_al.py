"""Acceptance probe: a few GSM8K-style questions with thinking on, greedy, against a running server.
usage: python3 gsm8k_al.py <tag> [port]   (read AL from the server's [spec-stats] lines)"""
import json, sys, time, urllib.request

PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 12345
QUESTIONS = [
    "Natalia sold clips to 48 of her friends in April, and then she sold half as many clips in May. How many clips did Natalia sell altogether in April and May?",
    "Weng earns $12 an hour for babysitting. Yesterday, she just did 50 minutes of babysitting. How much did she earn?",
    "Betty is saving money for a new wallet which costs $100. Betty has only half of the money she needs. Her parents decided to give her $15 for that purpose, and her grandparents twice as much as her parents. How much more money does Betty need to buy the wallet?",
    "James writes a 3-page letter to 2 different friends twice a week. How many pages does he write a year?",
]
tokens = wall = 0
for q in QUESTIONS:
    body = {"messages": [{"role": "user", "content": q + "\nPlease reason step by step, and put your final answer within \\boxed{}."}],
            "temperature": 0, "max_tokens": 512}
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t = time.time()
    r = json.load(urllib.request.urlopen(req, timeout=1800))
    wall += time.time() - t
    tokens += r["usage"]["completion_tokens"]
print(json.dumps({"tag": sys.argv[1], "tokens": tokens, "wall_tok_s": round(tokens / wall, 2)}))
