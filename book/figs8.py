"""figs8.py : Volume 8 figures (accelerators). Plots read book/data/vol8.json."""
import json, math, pathlib
from figs import Fig, FIGS
from figs0 import Plot

DATA = pathlib.Path(__file__).resolve().parent / "data"
def _j(n): return json.loads((DATA / n).read_text())

def roofline():
    d = _j('vol8.json')['roofline']
    f = Fig('roof', 1040, 340, 'The roofline model. Attainable performance is the lower of the compute peak and memory bandwidth × arithmetic intensity (operations per byte moved). The ridge point is where they meet: kernels to its left are memory-bound and a faster array does not help them. Dots: INT8 matrix tiles of an N×N systolic array with K-long dot products.')
    lx = lambda v: math.log10(v)
    p = Plot(f, 90, 20, 600, 260, (lx(0.5), lx(5000)), (lx(1), lx(50000)), 'arithmetic intensity (ops / byte, log)', '', xticks=(), yticks=())
    for v in (1, 10, 100, 1000): f.raw(f'<text class="ft t" x="{p.X(lx(v)):.0f}" y="296" text-anchor="middle">{v}</text>')
    for v in (1, 10, 100, 1000, 10000): f.raw(f'<text class="ft t" x="82" y="{p.Y(lx(v))+4:.0f}" text-anchor="end">{v}</text>')
    f.raw('<text class="ft s" x="40" y="150" text-anchor="middle" transform="rotate(-90 40 150)">GOP/s (log)</text>')
    cls = ['wave3', 'wave2', 'wave']
    for k, m in enumerate(d['machines']):
        pts = []
        for i in range(0, 41):
            x = 0.5 * (10000 ** (i / 40))
            y = min(m['peak_gops'], m['bw_gbs'] * x)
            if y >= 1: pts.append((lx(x), lx(y)))
        p.line(pts, cls=cls[k])
    for q in d['points']:
        if q['n'] in (8, 128):
            m = d['machines'][0] if q['n'] == 8 else d['machines'][1]
            p.mark(lx(q['intensity']), lx(min(m['peak_gops'], m['bw_gbs'] * q['intensity'])))
    x = 720
    for k, m in enumerate(d['machines']):
        f.text(x, 60 + k * 54, m['name'], anchor='start', cls=['ft r', 'ft c2', 'ft c'][k])
        f.text(x, 78 + k * 54, f"{m['peak_gops']:g} GOP/s, {m['bw_gbs']:g} GB/s, ridge {m['ridge']:g}", anchor='start', cls='ft t')
    return f.svg()

def systolicfig():
    f = Fig('sys', 1000, 340, 'Output-stationary systolic array (rtl/acc/acc_systolic.sv). Row i of A enters from the left delayed by i clocks, column j of B from the top delayed by j clocks; every processing element multiplies the pair passing through it into its own accumulator and forwards A right and B down. Operands are fetched once from memory and reused N times inside the array: that reuse is the whole point.')
    n = 4; x0, y0, s = 330, 70, 70
    for i in range(n):
        for j in range(n):
            f.box(x0 + j * s, y0 + i * s, 54, 54, 'PE', f'c{i}{j} +=', cls='iris' if i == j else 'blue')
            if j < n - 1: f.wire([(x0 + j * s + 54, y0 + i * s + 20), (x0 + (j + 1) * s, y0 + i * s + 20)])
            if i < n - 1: f.wire([(x0 + j * s + 34, y0 + i * s + 54), (x0 + j * s + 34, y0 + (i + 1) * s)])
        f.wire([(x0 - 40 - 18 * i, y0 + i * s + 20), (x0, y0 + i * s + 20)])
        for k in range(i): f.box(x0 - 36 - 18 * k, y0 + i * s + 12, 14, 16, '', cls='ox', r=1)
        f.text(x0 - 50 - 18 * i, y0 + i * s + 24, f'A row {i}', anchor='end', cls='ft t')
        f.wire([(x0 + i * s + 34, y0 - 30), (x0 + i * s + 34, y0)])
        f.text(x0 + i * s + 34, y0 - 36, f'B col {i}', cls='ft t')
    f.text(x0 - 120, y0 + 4 * s + 6, 'skew: ■ = 1 register', cls='ft s')
    x = 680
    rows = [('PE', 'INT8 × INT8 → INT32 accumulate, 1 per clock'), ('Peak', 'N² MACs per clock (2N² ops)'),
            ('Tile latency', 'K + 2(N − 1) clocks'), ('Reuse', 'each A and B byte used N times'),
            ('TPU v1', '256 × 256 = 65,536 MACs, 700 MHz'), ('Measured', '200 tiles bit-exact, 8 × 8')]
    for i, (a, b) in enumerate(rows):
        f.text(x, 80 + i * 40, a, anchor='start', cls='ft b'); f.text(x, 98 + i * 40, b, anchor='start', cls='ft s')
    return f.svg()

def gpusm():
    f = Fig('gpu', 1000, 330, 'A GPU streaming multiprocessor, simplified. Thousands of threads are grouped into warps of 32 that execute one instruction together (SIMT). While one warp waits for memory, the schedulers issue from another: latency is hidden by parallelism instead of caches and speculation. Tensor cores are small matrix units inside each SM.')
    f.box(20, 20, 640, 290, '', cls='ghost'); f.text(340, 40, 'streaming multiprocessor (SM)', cls='ft b')
    for q in range(4):
        x = 40 + q * 155
        f.box(x, 55, 140, 36, 'warp scheduler', 'dispatch 1 / clock', cls='iris')
        f.box(x, 98, 140, 40, 'register file', '64 KB per quadrant', cls='ox')
        f.box(x, 145, 66, 50, 'INT32', '×16', cls='blue'); f.box(x + 74, 145, 66, 50, 'FP32', '×16-32', cls='blue')
        f.box(x, 202, 140, 36, 'tensor core', 'matrix MMA', cls='hot')
    f.box(40, 248, 600, 50, 'L1 data cache / shared memory', '~128-256 KB, programmer-managed when used as shared memory', cls='ok')
    f.box(700, 40, 270, 60, 'L2 cache', 'tens of MB, shared by all SMs', cls='ok')
    f.box(700, 130, 270, 60, 'HBM / GDDR', '1-8 TB/s', cls='ox')
    f.wire([(660, 270), (690, 270), (690, 70), (700, 70)]); f.wire([(835, 100), (835, 130)])
    f.text(835, 230, 'warp = 32 threads in lock-step', cls='ft s'); f.text(835, 250, 'divergent branches: both paths run,', cls='ft s')
    f.text(835, 268, 'inactive lanes masked', cls='ft s'); f.text(835, 296, 'coalesced loads: 32 lanes → 1 burst', cls='ft s')
    return f.svg()

def quantacc():
    d = _j('vol8.json')['quant']
    a = d['accuracy']
    f = Fig('qacc', 900, 290, f'Measured test accuracy of a small neural network (64 hidden units, 8×8 handwritten digits, {d["test_images"]} test images) when weights and activations are quantised to fewer bits, with one scale factor per tensor. INT8 is indistinguishable from FP32; INT4 still holds on this small task; at 2 bits it collapses.')
    keys = ['fp32', 'int8', 'int6', 'int4', 'int3', 'int2']
    p = Plot(f, 80, 20, 520, 220, (-0.5, 5.5), (0, 1.1), '', 'accuracy', xticks=(), yticks=(0, 0.25, 0.5, 0.75, 1.0))
    for i, k in enumerate(keys):
        v = a[k]; X = p.X(i); Y = p.Y(v)
        f.raw(f'<rect class="fb {"ok" if v > 0.95 else "hot" if v < 0.5 else "ox"}" x="{X-28:.0f}" y="{Y:.0f}" width="56" height="{p.Y(0)-Y:.0f}"/>')
        f.text(X, Y - 6, f'{v:.3f}', cls='ft t'); f.text(X, 258, k.upper(), cls='ft m')
    e = d['matmul_rel_err']
    f.text(640, 60, 'matrix product 256×256,', anchor='start', cls='ft s'); f.text(640, 78, 'relative error:', anchor='start', cls='ft s')
    f.text(640, 104, f'INT8  {e["int8"]:.4f}', anchor='start', cls='ft m'); f.text(640, 124, f'INT4  {e["int4"]:.3f}', anchor='start', cls='ft m')
    return f.svg()

def xfmr():
    f = Fig('xf', 1000, 300, 'One transformer layer and where its time goes. Prefill (the prompt) multiplies large matrices: compute-bound, systolic arrays and tensor cores shine. Decode (one token at a time) reads every weight and the whole KV cache for each token: memory-bandwidth-bound, so tokens per second ≈ bandwidth ÷ bytes read per token.')
    blocks = [('LayerNorm', ''), ('Q K V', '3 matmuls d×d'), ('attention', 'softmax(QKᵀ/√d)·V'), ('output proj', 'd×d'),
              ('LayerNorm', ''), ('MLP', 'd×4d, 4d×d'), ]
    for i, (a, b) in enumerate(blocks):
        x = 20 + i * 160; f.box(x, 60, 140, 60, a, b, cls='hot' if a in ('attention',) else 'iris' if b else 'blue')
        if i < 5: f.wire([(x + 140, 90), (x + 160, 90)])
    f.box(330, 160, 180, 50, 'KV cache', '2 · layers · d · tokens', cls='ox'); f.wire([(250, 120), (330, 185)]); f.wire([(420, 160), (420, 120)])
    x = 560
    rows = [('weights per layer', '≈ 12 d² parameters'), ('prefill FLOPs', '≈ 2 · parameters · prompt tokens'),
            ('decode bytes/token', '≈ all weights + KV cache'), ('7B model, INT8', '≈ 7 GB read per token'),
            ('at 100 GB/s', '≈ 14 tokens/s upper bound')]
    for i, (a, b) in enumerate(rows):
        f.text(x, 170 + i * 24, a, anchor='start', cls='ft s'); f.text(x + 170, 170 + i * 24, b, anchor='start', cls='ft m')
    return f.svg()

FIGS.update({'roofline': roofline, 'systolicfig': systolicfig, 'gpusm': gpusm, 'quantacc': quantacc, 'xfmr': xfmr})
