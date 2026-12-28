"""How fast can an accelerator generate tokens? A first-order model of LLM inference (Silicon Atlas, Volume 8).
Decode reads every weight once per step (shared by the batch) and each sequence's KV cache; prefill is compute bound.
usage: python3 llm_bound.py"""

def model(params_b=70, layers=80, kv_heads=8, head_dim=128, wbytes=1.0, kvbytes=2.0):
    return dict(P=params_b * 1e9, L=layers, kvh=kv_heads, hd=head_dim, wb=wbytes, kb=kvbytes)

def kv_bytes_per_token(m):
    return 2 * m["L"] * m["kvh"] * m["hd"] * m["kb"]          # K and V, every layer

def decode(m, bw, flops, batch, ctx):
    weights = m["P"] * m["wb"]                                # bytes, read once per step
    kv = batch * ctx * kv_bytes_per_token(m)                  # bytes, every sequence's cache
    t_mem = (weights + kv) / bw
    t_cmp = batch * 2 * m["P"] / flops                        # 2 flops per parameter per token
    t = max(t_mem, t_cmp)
    return batch / t, "memory" if t_mem >= t_cmp else "compute", kv

if __name__ == "__main__":
    m = model()                                               # a 70B dense model, 8-bit weights, 16-bit KV cache, GQA with 8 KV heads
    bw, flops = 8e12, 2e15                                    # 8 TB/s of HBM, 2 PFLOP/s dense 8-bit
    print(f"KV cache per token: {kv_bytes_per_token(m) / 1024:.0f} KiB;  weights: {m['P'] * m['wb'] / 1e9:.0f} GB")
    print(f"{'batch':>5} {'context':>8} {'KV cache GB':>12} {'tokens/s':>10} {'per user':>9}  bound")
    for batch, ctx in ((1, 4096), (8, 4096), (32, 4096), (128, 4096), (32, 32768)):
        tps, bound, kv = decode(m, bw, flops, batch, ctx)
        print(f"{batch:5d} {ctx:8d} {kv / 1e9:12.1f} {tps:10.0f} {tps / batch:9.1f}  {bound}")
    # prefill of one 4096-token prompt is compute bound
    t = 4096 * 2 * m["P"] / flops
    print(f"prefill of 4096 tokens: {t * 1000:.0f} ms at full compute")
