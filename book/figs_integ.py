"""figs_integ.py : figures for the integration and sign-off additions (Volumes 6, 11, 12)."""
import json, pathlib
from figs import Fig, FIGS
from figs0 import Plot
DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(n): return json.loads((DATA / n).read_text())

def qosfig():
    d = _j("perf.json"); s = d["sweep"]
    f = Fig('vxqos', 900, 300, 'Display underflow against display bandwidth demand on one shared DRAM channel (tools/perf/soc_perf.py). Fixed priority (CPUs first) starves the display from 4 B/cycle; round robin holds to 5 and fails at 6; QoS (display urgent below half a buffer, DMA token-capped) never underflows, at the same CPU latency.')
    mx = max(max(r["rr"], r["fixed"], r["qos"]) for r in s)
    p = Plot(f, 80, 20, 520, 220, (2, 6), (0, mx * 1.05), 'display demand (bytes per cycle)', 'underflow cycles (60 k)', xticks=(2, 3, 4, 5, 6), yticks=(0, 10000, 20000))
    for k, cls in (("fixed", "wave3"), ("rr", "wave"), ("qos", "wave2")):
        p.line([(r["rate"], r[k]) for r in s], cls=cls)
        for r in s: p.mark(r["rate"], r[k], "")
    f.text(640, 60, 'fixed priority (red)', anchor='start', cls='ft r'); f.text(640, 80, 'round robin (blue)', anchor='start', cls='ft c'); f.text(640, 100, 'QoS with urgency (green)', anchor='start', cls='ft c2')
    return f.svg()

def powerfig():
    d = _j("power.json")
    f = Fig('vxpwr', 900, 290, f'Power of ps_timer on SKY130 HD (tt, 1.8 V, 100 MHz) from gate-level switching activity. Clock gating the counter and PWM groups saves {d["saving_idle_pct"]} % when idle; the register file is still clocked every cycle, which is the next thing to gate.')
    rows = [("active, no gating", d["nocg"]["phases"][0]), ("active, gated", d["cg"]["phases"][0]), ("idle, no gating", d["nocg"]["phases"][1]), ("idle, gated", d["cg"]["phases"][1])]
    mx = max(r["total_uw"] for _, r in rows)
    for i, (nm, r) in enumerate(rows):
        y = 30 + i * 56; x = 220
        f.text(210, y + 22, nm, anchor='end', cls='ft b')
        w1 = r["switching_uw"] / mx * 480; w2 = r["internal_uw"] / mx * 480
        f.raw(f'<rect class="fb ok" x="{x}" y="{y}" width="{w1:.0f}" height="30"/>')
        f.raw(f'<rect class="fb hot" x="{x + w1:.0f}" y="{y}" width="{w2:.0f}" height="30"/>')
        f.text(x + w1 + w2 + 8, y + 20, f'{r["total_uw"]:.0f} µW', anchor='start', cls='ft t')
    f.text(220, 260, 'green: net switching (½CV²)   red: cell internal energy (Liberty internal_power)', anchor='start', cls='ft s')
    return f.svg()

def mbistfig():
    d = _j("mbist.json"); rows = d["rows"]
    f = Fig('vxmb', 900, 290, f'Faults detected out of 200 injected per class, March C- ({d["cycles_c"]} cycles for {d["words"]} words) against MATS+ ({d["cycles_m"]} cycles). MATS+ never reads after its last write, so it misses every down-transition fault and half of the idempotent coupling faults.')
    for i, r in enumerate(rows):
        x = 90 + i * 110
        for k, (v, cls) in enumerate(((r["marchc"], "ok"), (r["mats"], "hot"))):
            h = v / 200 * 180; f.raw(f'<rect class="fb {cls}" x="{x + k * 40}" y="{220 - h:.0f}" width="34" height="{h:.0f}"/>')
            f.text(x + k * 40 + 17, 214 - h, str(v), cls='ft t')
        f.text(x + 37, 240, r["fault"], cls='ft s')
    f.raw('<line class="ax" x1="80" y1="220" x2="870" y2="220"/>')
    f.text(90, 268, 'green: March C-   red: MATS+', anchor='start', cls='ft s')
    return f.svg()

FIGS.update({'qosfig': qosfig, 'powerfig': powerfig, 'mbistfig': mbistfig})
