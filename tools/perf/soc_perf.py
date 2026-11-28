#!/usr/bin/env python3
"""soc_perf.py : SoC-level performance and QoS model (Volume 6, chapter "SoC architecture for leads").
Cycle-level model of one DRAM channel shared by four masters:
  cpu0, cpu1   cache-line misses (64 B), latency-sensitive, one outstanding miss each, random think time
  dma          bulk copy, up to 4 outstanding 64 B reads, wants as much bandwidth as it can get
  display      isochronous: drains a 2 KiB line buffer at a fixed rate; must never underflow (a visible glitch)
DRAM: each 64 B request occupies the channel 4 cycles (16 B/cycle peak) plus 4 for a row miss
(row-hit probability 0.6); fixed 30-cycle access latency after the slot.
Arbitration policies compared
  rr        round robin over requesting masters
  fixed     fixed priority cpu > dma > display
  qos       display urgent when its buffer is below 50 % (then highest), else round robin;
            DMA capped by a token bucket at 60 % of peak bandwidth
Writes book/data/perf.json."""
import json, pathlib, random
ROOT = pathlib.Path(__file__).resolve().parents[2]

def run(policy, disp_rate=4.0, cycles=200000, seed=6):
    rng = random.Random(seed)
    masters = ["cpu0", "cpu1", "dma", "display"]
    pend = {m: 0 for m in masters}; outstanding = {m: 0 for m in masters}; issued_at = {m: [] for m in masters}
    lat = {m: [] for m in masters}; bytes_ = {m: 0 for m in masters}
    think = {"cpu0": 0, "cpu1": 0}; buf = 2048.0; underflow = 0; tokens = 0.0; rr = 0
    busy_until = 0; inflight = []                                    # (done_cycle, master)
    for t in range(cycles):
        # requests
        for c in ("cpu0", "cpu1"):
            if outstanding[c] == 0 and pend[c] == 0:
                if think[c] <= 0: pend[c] = 1; issued_at[c].append(t); think[c] = rng.randint(20, 120)
                else: think[c] -= 1
        if pend["dma"] + outstanding["dma"] < 4: pend["dma"] += 1; issued_at["dma"].append(t)
        if buf + 64 * (pend["display"] + outstanding["display"]) <= 2048 - 64: pend["display"] += 1; issued_at["display"].append(t)
        buf -= disp_rate
        if buf < 0: underflow += 1; buf = 0
        tokens = min(tokens + 0.6 * 16, 256)
        # completions
        for d, m in [x for x in inflight if x[0] == t]:
            outstanding[m] -= 1; bytes_[m] += 64; lat[m].append(t - issued_at[m].pop(0))
            if m == "display": buf += 64
        inflight = [x for x in inflight if x[0] > t]
        # arbitration when the channel is free
        if t >= busy_until:
            cand = [m for m in masters if pend[m] > 0]
            if policy == "qos":
                cand = [m for m in cand if m != "dma" or tokens >= 64]
            pick = None
            if cand:
                if policy == "fixed": pick = next(m for m in ("cpu0", "cpu1", "dma", "display") if m in cand)
                elif policy == "qos" and "display" in cand and buf < 1024: pick = "display"
                else:
                    for k in range(4):
                        m = masters[(rr + k) % 4]
                        if m in cand: pick = m; rr = (rr + k + 1) % 4; break
            if pick:
                if pick == "dma" and policy == "qos": tokens -= 64
                pend[pick] -= 1; outstanding[pick] += 1
                occ = 4 + (0 if rng.random() < 0.6 else 4); busy_until = t + occ
                inflight.append((t + occ + 30, pick))
    f = lambda m: sum(lat[m]) / len(lat[m]) if lat[m] else 0
    p99 = lambda m: sorted(lat[m])[int(0.99 * len(lat[m]))] if lat[m] else 0
    return dict(policy=policy, cpu_avg=round((f("cpu0") + f("cpu1")) / 2, 1), cpu_p99=max(p99("cpu0"), p99("cpu1")),
                dma_gbps=round(bytes_["dma"] / cycles * 0.5, 2),     # at 500 MHz: bytes/cycle * 0.5 GB/s
                display_underflow_cycles=underflow, util=round(sum(bytes_.values()) / cycles / 16 * 100, 1))

res = {"policies": [run(p) for p in ("rr", "fixed", "qos")]}
res["sweep"] = [dict(rate=r, **{p: run(p, disp_rate=r, cycles=60000)["display_underflow_cycles"] for p in ("rr", "fixed", "qos")}) for r in (2, 3, 4, 5, 6)]
(ROOT / "book/data/perf.json").write_text(json.dumps(res, indent=1))
for r in res["policies"]: print(r)
print(res["sweep"])
