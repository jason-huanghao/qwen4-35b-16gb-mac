"""DFlash2 drafter body (RadixArk/Qwen4-35B-A3B-Dflash2) as a Core ML model, to run it on the Neural Engine.

Mirrors sushi's `src/dflash.zig` block forward: 5 layers, grouped dynamic causal convs around attention and MLP,
per-head q/k RMS norm, neox RoPE, sliding-window GQA over the cached context plus a causal block of 8 rows.
The context K/V (one window per layer) and the attention bias come in as inputs; the output is the post-norm hidden
of the block, which the GPU side projects through the trunk's output head.

usage: python dflash2_coreml.py convert [--window 2047] [--quant none|int8|int4]
       python dflash2_coreml.py parity   (PyTorch fp32 vs Core ML on each compute unit)
       python dflash2_coreml.py bench [--seconds 20]
"""
import argparse, json, os, sys, time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from safetensors.torch import load_file

DRAFTER = os.path.expanduser("~/.sushi/models/drafters/Qwen4-35B-A3B-Dflash2")
OUT = os.path.dirname(os.path.abspath(__file__))
BLOCK = 8


def rms(x, w, eps, c=1.0):
    """RMS norm of x / c (the same result: the norm ignores scale), so x * x cannot overflow fp16."""
    y = x * (1.0 / c) if c != 1.0 else x
    return y * torch.rsqrt(y.pow(2).mean(-1, keepdim=True) + eps) * w


def dyn_conv(h, dyn, base, group):
    """out[t] = sum_tap (base[tap] + dyn[t, tap, g]) * h[t - tap], zero before the block start."""
    out = None
    for tap in range(base.shape[0]):
        shifted = h if tap == 0 else F.pad(h, (0, 0, tap, 0))[:, :BLOCK]
        d = dyn[:, :, tap, :].repeat_interleave(group, dim=-1)  # [1, L, H]
        term = shifted * (base[tap] + d)
        out = term if out is None else out + term
    return out


def rope(x, cos, sin):
    half = 64
    rot = torch.cat([-x[..., half:], x[..., :half]], -1)
    return x * cos + rot * sin


# fp16 layout (Neural Engine): layer 0's MLP writes ~1e7 into a few residual channels (fp16 tops out at 65504).
# From there the residual stream is carried divided by RES: o_proj and down_proj outputs are scaled by 1/RES, the
# up_proj output by 1/UP (given back after down_proj) so the SwiGLU product stays small, and norms divide by NORM_C
# before squaring. The scales are multiplies on activations, not folded into weights: folded, the int8 weight
# scales fall into fp16 subnormals, which the Neural Engine flushes to zero.
RES, UP, NORM_C = 1024.0, 32.0, 256.0


class Layer(nn.Module):
    def __init__(self, w, i, cfg, fp16_safe=False):
        super().__init__()
        p = f"layers.{i}."
        g = lambda k: nn.Parameter(w[p + k], requires_grad=False)
        self.in_norm, self.post_norm = g("input_layernorm.weight"), g("post_attention_layernorm.weight")
        self.q, self.k, self.v, self.o = (g(f"self_attn.{n}_proj.weight") for n in "qkvo")
        self.q_norm, self.k_norm = g("self_attn.q_norm.weight"), g("self_attn.k_norm.weight")
        self.gate, self.up, self.down = (g(f"mlp.{n}_proj.weight") for n in ("gate", "up", "down"))
        self.a_kp, self.a_base = g("attention_conv.kernel_projection.weight"), g("attention_conv.base_kernel")
        self.m_kp, self.m_base = g("mlp_conv.kernel_projection.weight"), g("mlp_conv.base_kernel")
        self.cfg = cfg
        self.scale = cfg["hd"] ** -0.5
        self.first, self.safe = i == 0, fp16_safe

    def conv_prep(self, x, kp, base):
        c = self.cfg
        dyn = F.linear(x, kp).reshape(1, BLOCK, 2, c["k"], c["hidden"] // c["group"])
        return dyn_conv(x, dyn[:, :, 0], base[0], c["group"]), dyn[:, :, 1]

    def forward(self, x, k_ctx, v_ctx, bias, cos, sin):
        c = self.cfg
        L, nh, nkv, hd = BLOCK, c["heads"], c["kv"], c["hd"]
        nc = NORM_C if self.safe and not self.first else 1.0
        h, fin = self.conv_prep(rms(x, self.in_norm, c["eps"], nc), self.a_kp, self.a_base)
        q = rms(F.linear(h, self.q).reshape(1, L, nh, hd), self.q_norm, c["eps"]).transpose(1, 2)
        k = rms(F.linear(h, self.k).reshape(1, L, nkv, hd), self.k_norm, c["eps"]).transpose(1, 2)
        v = F.linear(h, self.v).reshape(1, L, nkv, hd).transpose(1, 2)
        q, k = rope(q, cos, sin), rope(k, cos, sin)
        # GQA without copying K/V: the nh/nkv query heads of one KV head become extra query rows.
        rep = nh // nkv
        K = torch.cat([k_ctx, k], 2)
        V = torch.cat([v_ctx, v], 2)
        qg = q.reshape(1, nkv, rep * L, hd)
        att = torch.softmax((qg @ K.transpose(-1, -2)) * self.scale + bias.repeat(1, 1, rep, 1), -1) @ V
        o = F.linear(att.reshape(1, nh, L, hd).transpose(1, 2).reshape(1, L, nh * hd), self.o)
        if self.safe and not self.first:
            o = o * (1.0 / RES)
        x = x + dyn_conv(o, fin, self.a_base[1], c["group"])
        h, fin = self.conv_prep(rms(x, self.post_norm, c["eps"], nc), self.m_kp, self.m_base)
        if self.safe and self.first:
            x = x * (1.0 / RES)
        up = F.linear(h, self.up)
        if self.safe:
            up = up * (1.0 / UP)
        down = F.linear(F.silu(F.linear(h, self.gate)) * up, self.down)
        if self.safe:
            down = down * (UP / RES)
        return x + dyn_conv(down, fin, self.m_base[1], c["group"])


class Body(nn.Module):
    def __init__(self, dtype=torch.float16, fp16_safe=False):
        super().__init__()
        cfg = json.load(open(f"{DRAFTER}/config.json"))
        d = cfg["dflash_config"]
        self.cfg = dict(heads=cfg["num_attention_heads"], kv=cfg["num_key_value_heads"], hd=cfg["head_dim"],
                        eps=cfg["rms_norm_eps"], k=d["conv_kernel_size"], group=d["conv_group_size"],
                        theta=cfg["rope_theta"], layers=cfg["num_hidden_layers"], hidden=cfg["hidden_size"])
        w = {k: v.to(dtype) for k, v in load_file(f"{DRAFTER}/model.safetensors").items()
             if k.startswith(("layers.", "norm."))}
        self.layers = nn.ModuleList(Layer(w, i, self.cfg, fp16_safe) for i in range(self.cfg["layers"]))
        self.safe = fp16_safe
        self.norm = nn.Parameter(w["norm.weight"], requires_grad=False)

    def forward(self, x, k_ctx, v_ctx, bias, cos, sin):
        for i, layer in enumerate(self.layers):
            x = layer(x, k_ctx[i], v_ctx[i], bias, cos, sin)
        return rms(x, self.norm, self.cfg["eps"], NORM_C if self.safe else 1.0)


def example_inputs(body, window, dtype, seed=0, ctx_len=None):
    """A block at absolute position `pos` after `ctx_len` valid context rows (the rest of the window is masked)."""
    c = body.cfg
    g = torch.Generator().manual_seed(seed)
    ctx_len = window if ctx_len is None else ctx_len
    pos = 5000
    x = torch.randn(1, BLOCK, c["hidden"], generator=g) * 0.02
    k_ctx = torch.randn(c["layers"], 1, c["kv"], window, c["hd"], generator=g)
    v_ctx = torch.randn(c["layers"], 1, c["kv"], window, c["hd"], generator=g) * 0.5
    bias = torch.zeros(1, 1, BLOCK, window + BLOCK)
    bias[..., : window - ctx_len] = -1e4  # unused window slots
    causal = torch.triu(torch.ones(BLOCK, BLOCK, dtype=torch.bool), 1)
    bias[0, 0, :, window:][causal] = -1e4
    inv = 1.0 / (c["theta"] ** (torch.arange(0, c["hd"], 2).float() / c["hd"]))
    ang = torch.outer(torch.arange(pos, pos + BLOCK).float(), inv)
    ang = torch.cat([ang, ang], -1)
    return [t.to(dtype) for t in (x, k_ctx, v_ctx, bias, ang.cos(), ang.sin())]


NAMES = ["x", "k_ctx", "v_ctx", "bias", "cos", "sin"]


def path(window, quant):
    return f"{OUT}/dflash2_body_w{window}_{quant}.mlpackage"


def convert(window, quant):
    import coremltools as ct
    import coremltools.optimize as cto
    body = Body(torch.float32, fp16_safe=True).eval()
    ex = example_inputs(body, window, torch.float32)
    traced = torch.jit.trace(body, ex)
    ml = ct.convert(traced, inputs=[ct.TensorType(name=n, shape=t.shape, dtype=np.float16) for n, t in zip(NAMES, ex)],
                    outputs=[ct.TensorType(name="hidden", dtype=np.float16)],
                    compute_precision=ct.precision.FLOAT16, minimum_deployment_target=ct.target.macOS15,
                    convert_to="mlprogram")
    if quant != "none":
        op = (cto.coreml.OpLinearQuantizerConfig(mode="linear_symmetric", dtype="int8", granularity="per_channel")
              if quant == "int8" else
              cto.coreml.OpLinearQuantizerConfig(mode="linear_symmetric", dtype="int4", granularity="per_block",
                                                 block_size=32))
        ml = cto.coreml.linear_quantize_weights(ml, cto.coreml.OptimizationConfig(op_type_configs={"linear": op}))
    ml.save(path(window, quant))
    print("saved", path(window, quant))


def load(window, quant, unit):
    import coremltools as ct
    return ct.models.MLModel(path(window, quant), compute_units=getattr(ct.ComputeUnit, unit))


def parity(window, quant):
    body = Body(torch.float32).eval()
    ex = example_inputs(body, window, torch.float32, seed=1, ctx_len=window // 2)
    with torch.no_grad():
        ref = body(*ex).numpy()
    feed = {n: t.numpy().astype(np.float16) for n, t in zip(NAMES, ex)}
    with torch.no_grad():
        safe = Body(torch.float32, fp16_safe=True).eval()(*ex).numpy()
    print(f"fp16-safe layout in fp32: max|diff| {np.abs(safe - ref).max():.5f}")
    for unit in ("CPU_AND_NE", "CPU_AND_GPU", "CPU_ONLY"):
        out = load(window, quant, unit).predict(feed)["hidden"].astype(np.float32)
        cos = (out * ref).sum(-1) / (np.linalg.norm(out, axis=-1) * np.linalg.norm(ref, axis=-1))
        print(f"{unit:12s} max|diff| {np.abs(out - ref).max():.4f}  row cosine min {cos.min():.5f}")


def bench(window, quant, seconds):
    body_cfg = Body.__new__(Body)
    body_cfg.cfg = dict(hidden=2048, layers=5, kv=2, hd=128, theta=1e7)
    feed = {n: t.numpy().astype(np.float16) for n, t in zip(NAMES, example_inputs(body_cfg, window, torch.float32))}
    for unit in ("CPU_AND_NE", "CPU_AND_GPU", "CPU_ONLY"):
        m = load(window, quant, unit)
        for _ in range(5):
            m.predict(feed)
        times, end = [], time.time() + seconds
        while time.time() < end:
            t = time.perf_counter(); m.predict(feed); times.append((time.perf_counter() - t) * 1e3)
        t = np.array(times)
        print(f"{unit:12s} w{window} {quant:5s} n={len(t)} median {np.median(t):.2f} ms  p10 {np.percentile(t, 10):.2f}  p90 {np.percentile(t, 90):.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["convert", "parity", "bench"])
    ap.add_argument("--window", type=int, default=2047)
    ap.add_argument("--quant", default="none")
    ap.add_argument("--seconds", type=float, default=15)
    a = ap.parse_args()
    {"convert": lambda: convert(a.window, a.quant), "parity": lambda: parity(a.window, a.quant),
     "bench": lambda: bench(a.window, a.quant, a.seconds)}[a.cmd]()
