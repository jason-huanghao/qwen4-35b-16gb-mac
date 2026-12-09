"""Ask a running server every problem, grade, and save as it goes.
usage: python3 quality.py <tag> [--max-tokens N] [--only tools|math|code]"""
import argparse, json, re, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from problems import CODE, MATH, TOOLS, TOOL_CASES  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("tag")
ap.add_argument("--max-tokens", type=int, default=14000)
ap.add_argument("--only", choices=["tools", "math", "code"])
ap.add_argument("--port", type=int, default=12345)
ap.add_argument("--effort", default="medium")
ap.add_argument("--temp", type=float, default=0.6)
args = ap.parse_args()


def ask(prompt, thinking, tools=None):
    body = {"messages": [{"role": "user", "content": prompt}], "temperature": args.temp, "top_p": 0.95, "top_k": 20, "max_tokens": args.max_tokens,
            "enable_thinking": thinking, "chat_template_kwargs": {"enable_thinking": thinking}}
    if thinking:
        body["reasoning_effort"] = args.effort
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(f"http://127.0.0.1:{args.port}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    start = time.time()
    r = json.load(urllib.request.urlopen(req, timeout=7200))
    c = r["choices"][0]
    return c["message"], r["usage"]["completion_tokens"], time.time() - start, c["finish_reason"]


def run_code(reply, tests):
    """Run model-written code in a macOS sandbox: no network, no reads under /Users, writes only in a temp folder."""
    blocks = re.findall(r"```(?:python)?\n(.*?)```", reply, re.S)
    if not blocks:
        return False
    with tempfile.TemporaryDirectory() as d:
        d = str(Path(d).resolve())
        Path(d, "t.py").write_text(max(blocks, key=len) + "\n" + tests)
        profile = ('(version 1)(allow default)(deny network*)(deny file-read* (subpath "/Users"))'
                   f'(deny file-write*)(allow file-write* (subpath "{d}"))')
        try:
            return subprocess.run(["sandbox-exec", "-p", profile, "/usr/bin/python3", "-I", "t.py"], cwd=d,
                                  capture_output=True, timeout=60, env={"PATH": "/usr/bin:/bin"}).returncode == 0
        except subprocess.TimeoutExpired:
            return False


items = []
if args.only in (None, "tools"):
    items += [("tool", i, p, (n, chk)) for i, (p, n, chk) in enumerate(TOOL_CASES, 1)]
if args.only in (None, "code"):
    items += [("code", i, p + " Reply with one Python code block.", t) for i, (p, t) in enumerate(CODE, 1)]
if args.only in (None, "math"):
    items += [("math", i, p + " Give the final answer on the last line as 'ANSWER: <integer>'.", f)
              for i, (f, p) in enumerate(MATH, 1)]

path = HERE / f"quality-{args.tag}.json"
out = json.loads(path.read_text()) if path.exists() else []
done = {o["id"] for o in out}
for kind, i, prompt, check in items:
    if f"{kind}{i}" in done:
        continue
    msg, tokens, secs, finish = ask(prompt, kind != "tool", TOOLS if kind == "tool" else None)
    reply = msg.get("content") or ""
    if kind == "math":
        found = re.findall(r"ANSWER:\s*\**\$?\\?(?:boxed\{)?\s*([0-9][0-9,]*)", reply)
        ok = bool(found) and int(found[-1].replace(",", "")) == check()
    elif kind == "code":
        ok = run_code(reply, check)
    else:
        calls = msg.get("tool_calls") or []
        name, chk = check
        if name is None:
            ok = not calls and "144" in reply
        else:
            try:
                f = calls[0]["function"]
                ok = len(calls) == 1 and f["name"] == name and bool(chk(json.loads(f["arguments"])))
            except Exception:
                ok = False
        reply = reply or json.dumps(calls, ensure_ascii=False)
    out.append({"id": f"{kind}{i}", "ok": ok, "tokens": tokens, "secs": round(secs, 1), "finish": finish, "reply": reply})
    print(f"{args.tag} {kind}{i}: {'PASS' if ok else 'FAIL'} {tokens} tok {secs:.0f}s {finish}", flush=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1))

secs = sum(o["secs"] for o in out)
print(f"{args.tag} TOTAL {sum(o['ok'] for o in out)}/{len(out)}, cut off {sum(o['finish'] == 'length' for o in out)}, "
      f"{sum(o['tokens'] for o in out)} tokens, {secs / 60:.1f} min", flush=True)
