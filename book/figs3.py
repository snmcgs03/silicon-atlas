"""figs3.py : figures for the hard topics of Volumes 4, 5 and 6 (prediction, caches, out-of-order,
coherence, AXI, the store buffer, the non-blocking L2, DRAM ordering, debug, quad SPI)."""
from figs import Fig, FIGS
from figs0 import circle, arc, loop

# ---------------------------------------------------------------- Volume 4
def bpred():
    f = Fig('bp', 1000, 330, 'Left: the 2-bit saturating counter: a branch must be mispredicted twice before a strongly biased prediction flips, so a loop exit costs one misprediction, not two. Right: gshare indexes the counter table with pc XOR global history, so one branch uses different counters in different contexts; the BTB supplies the target.')
    names = [('00', 'strong\nnot taken'), ('01', 'weak\nnot taken'), ('10', 'weak\ntaken'), ('11', 'strong\ntaken')]
    xs = [60, 200, 340, 480]
    for (c, n), x in zip(names, xs):
        circle(f, x, 150, 40, c, 'hot' if c < '10' else 'ok')
        for k, ln in enumerate(n.split('\n')): f.text(x, 214 + 15 * k, ln, cls='ft s')
    for i in range(3):
        arc(f, xs[i] + 34, 128, xs[i + 1] - 34, 128, 30, label='T')
        arc(f, xs[i + 1] - 34, 172, xs[i] + 34, 172, 30, label='N', ly=8)
    loop(f, 60, 150, 40, 'N', up=True); loop(f, 480, 150, 40, 'T', up=True)
    f.text(270, 300, 'T = branch taken, N = not taken; predict taken in 10 and 11', cls='ft l')
    # gshare
    x0 = 590
    f.box(x0, 40, 90, 40, 'pc', cls='iris'); f.box(x0, 110, 90, 40, 'history', '9 bits', cls='iris')
    f.raw(f'<circle class="fb ox" cx="{x0+150}" cy="95" r="16"/>'); f.text(x0 + 150, 100, '⊕', cls='ft b')
    f.wire([(x0 + 90, 60), (x0 + 140, 85)]); f.wire([(x0 + 90, 130), (x0 + 140, 105)])
    f.box(x0 + 200, 40, 110, 140, '512 × 2-bit', 'counters', cls='blue'); f.wire([(x0 + 166, 95), (x0 + 200, 95)])
    f.box(x0 + 200, 200, 110, 70, 'BTB', '64 entries, tag', cls='ok'); f.wire([(x0 + 45, 80), (x0 + 45, 235), (x0 + 200, 235)])
    f.wire([(x0 + 310, 110), (x0 + 340, 110)]); f.text(x0 + 346, 114, 'taken?', anchor='start', cls='ft c')
    f.wire([(x0 + 310, 235), (x0 + 340, 235)]); f.text(x0 + 346, 239, 'target', anchor='start', cls='ft c')
    f.text(x0 + 180, 300, 'training in EX: counter ± 1, history ← {history, outcome}', cls='ft l')
    return f.svg()

def cacheaddr():
    f = Fig('ca', 1000, 330, 'How a 2-way set-associative cache with 64 sets and 16-byte lines splits a 32-bit address. The index picks one set; both ways\' tags are compared in parallel; a match selects that way\'s data, and the offset picks the word. On a miss, LRU picks the victim way.')
    fields = [('tag', 22, 'blue'), ('index', 6, 'iris'), ('offset', 4, 'ok')]
    x = 60
    for n, w, cls in fields:
        W = w * 22; f.box(x, 30, W, 40, n, f'{w} bits', cls=cls, r=0); x += W
    f.text(60, 24, '31', anchor='start', cls='ft t'); f.text(x, 24, '0', anchor='end', cls='ft t')
    f.text(60 + 22 * 22, 24, '10 | 9', cls='ft t'); f.text(60 + 28 * 22, 24, '4 | 3', cls='ft t')
    for wy, y0 in enumerate([110, 210]):
        f.text(30, y0 + 40, f'way {wy}', anchor='middle', cls='ft s')
        f.box(60, y0, 40, 80, 'V D', cls='', r=0); f.box(100, y0, 220, 80, 'tag array', '64 × 22 bits', cls='blue', r=0)
        f.box(320, y0, 320, 80, 'data array', '64 × 16 bytes', cls='ox', r=0)
        f.raw(f'<rect class="fill" x="61" y="{y0+58}" width="578" height="12"/>')
        f.raw(f'<circle class="fb" cx="700" cy="{y0+40}" r="18"/>'); f.text(700, y0 + 45, '=', cls='ft b')
        f.wire([(320, y0 + 64), (660, y0 + 64), (684, y0 + 48)], arrow=True, cls='thin')
    f.wire([(60 + 11 * 22, 70), (60 + 11 * 22, 96), (720, 96), (720, 120)], cls='acc'); f.text(500, 90, 'tag compare', cls='ft c')
    f.wire([(60 + 25 * 22, 70), (60 + 25 * 22, 168)], cls='fwd2'); f.text(60 + 25 * 22 + 6, 104, 'set', anchor='start', cls='ft c2')
    f.box(780, 150, 90, 100, 'hit way', 'mux', cls='iris'); f.wire([(718, 150), (780, 180)]); f.wire([(718, 250), (780, 220)])
    f.wire([(870, 200), (940, 200)]); f.text(945, 196, 'word', anchor='start', cls='ft b'); f.text(945, 212, '(offset)', anchor='start', cls='ft t')
    f.text(500, 318, 'highlighted row: the set selected by index; hit = valid ∧ tag equal, in either way', cls='ft l')
    return f.svg()

def ooo():
    f = Fig('ooo', 1000, 320, 'An out-of-order core. Instructions enter in order (fetch, decode, rename), wait in issue queues until their operands are ready, execute out of order, and leave in order from the reorder buffer. Renaming removes false dependences; the ROB keeps traps precise.')
    order = [('Fetch', '+ predict'), ('Decode', ''), ('Rename', 'RAT, free list')]
    for i, (a, b) in enumerate(order):
        f.box(20 + i * 130, 60, 112, 56, a, b, cls='iris')
        f.wire([(132 + i * 130, 88), (150 + i * 130, 88)])
    f.box(410, 30, 150, 50, 'issue queue', 'ALU', cls='blue'); f.box(410, 90, 150, 50, 'issue queue', 'load/store', cls='blue')
    f.box(410, 150, 150, 50, 'issue queue', 'mul/div, FP', cls='blue')
    f.wire([(392, 88), (410, 55)]); f.wire([(392, 88), (410, 115)]); f.wire([(392, 88), (410, 175)])
    for k, (n, y) in enumerate([('ALU ×2', 30), ('LSU', 90), ('MUL / FPU', 150)]):
        f.box(610, y, 120, 50, n, cls='ok'); f.wire([(560, y + 25), (610, y + 25)])
    f.box(610, 220, 120, 50, 'physical', 'register file', cls='ox'); f.box(410, 220, 150, 50, 'load/store', 'queues', cls='ox')
    f.wire([(730, 55), (790, 55), (790, 245), (730, 245)], cls='fwd'); f.text(800, 150, 'wakeup:', anchor='start', cls='ft c'); f.text(800, 166, 'broadcast tag', anchor='start', cls='ft c')
    f.box(20, 220, 372, 56, 'Reorder buffer (ROB)', 'program order: commit at the head, in order', cls='hot')
    f.wire([(206, 116), (206, 220)], cls='thin dash'); f.text(214, 170, 'allocate', anchor='start', cls='ft t')
    f.wire([(670, 270), (670, 300), (206, 300), (206, 276)], cls='fwd2'); f.text(440, 314, 'complete (out of order) → mark done in the ROB', cls='ft c2')
    f.text(500, 14, 'in order  →  out of order  →  in order', cls='ft b')
    return f.svg()

def dualissue():
    f = Fig('di', 1200, 230, 'Dual issue: two instructions per clock enter the pipeline when they are independent and use different units. A dependent pair (add then use) splits: the second waits a clock. Measured gains in Volume 4 come from how often adjacent pairs can pair up.')
    st = ['IF', 'ID', 'EX', 'MEM', 'WB']
    ins = [('add  a0, a1, a2', 0), ('lw   t0, 0(s0)', 0), ('sub  a3, a0, a4', 1), ('xor  t1, t2, t3', 1), ('or   a5, a3, t1', 2)]
    for c in range(8): f.text(300 + c * 80 + 36, 20, f'clk {c+1}', cls='ft t')
    for i, (s, start) in enumerate(ins):
        y = 32 + i * 38; f.text(20, y + 20, s, anchor='start', cls='ft m')
        for k, n in enumerate(st): f.box(300 + (start + k) * 80, y, 72, 30, n, cls='stg ' + n.lower())
    f.text(880, 74, 'pair 1: independent', anchor='start', cls='ft c2')
    f.text(880, 150, 'pair 2: sub uses a0 (forwarded)', anchor='start', cls='ft c')
    f.text(880, 200, 'or needs a3 and t1:', anchor='start', cls='ft r'); f.text(880, 216, 'issues one clock later', anchor='start', cls='ft r')
    return f.svg()

# ---------------------------------------------------------------- Volume 5
def mesi():
    f = Fig('mesi', 1000, 360, 'MESI, as seen by one cache line in one L1. Solid arcs: this hart\'s own loads and stores. Dashed arcs: requests snooped from other harts. Exclusive lets a hart that read a line nobody else holds write it without a bus transaction; Modified means this cache owns the only up-to-date copy.')
    pos = {'I': (150, 260), 'S': (150, 90), 'E': (520, 260), 'M': (520, 90)}
    sub = {'I': 'invalid', 'S': 'shared, clean', 'E': 'exclusive, clean', 'M': 'modified, dirty'}
    cls = {'I': '', 'S': 'blue', 'E': 'ok', 'M': 'hot'}
    for k, (x, y) in pos.items(): circle(f, x, y, 46, k, cls[k], sub=sub[k])
    arc(f, 150, 214, 150, 136, 30, label='load, others have it', lx=70)
    arc(f, 196, 260, 474, 260, 30, label='load, nobody has it', ly=34)
    arc(f, 190, 228, 486, 122, 0, label='store (read-for-ownership)', ly=-14)
    arc(f, 196, 90, 474, 90, -30, label='store (upgrade)', ly=-8)
    arc(f, 520, 214, 520, 136, 30, label='store (silent)', lx=-56)
    arc(f, 474, 104, 196, 104, 30, cls='dash', label='snoop read: write back', ly=18)
    arc(f, 474, 246, 196, 250, -30, cls='dash', label='snoop read', ly=-6)
    arc(f, 110, 136, 110, 214, 30, cls='dash', label='snoop write', lx=-36)
    arc(f, 560, 136, 560, 214, -30, cls='dash', label='snoop write:', lx=50)
    f.text(610, 192, 'write back', cls='ft c')
    x = 700
    f.text(x, 60, 'Invariants checked every clock', anchor='start', cls='ft b')
    for i, t in enumerate(['single writer: at most one M or E', 'M or E excludes every other copy', 'S copies all equal memory',
                           'a load returns the last store', '(tb/tb_mp.sv, five checkers)']):
        f.text(x, 88 + i * 22, '• ' + t if i < 4 else t, anchor='start', cls='ft s' if i < 4 else 'ft l')
    return f.svg()

def snoopdir():
    f = Fig('sd', 1000, 300, 'Snooping versus a directory. Left: every miss is broadcast on a shared bus and every cache checks its tags; simple, ordered, but bus bandwidth and snoop energy grow with the number of cores. Right: a home node keeps a presence bit per cache and sends probes only to caches that may hold the line; this scales, at the cost of directory storage and more message types.')
    for i in range(4): f.box(30 + i * 110, 40, 90, 50, f'hart {i} L1', cls='blue')
    f.wire([(20, 140), (460, 140)], arrow=False, cls='bus'); f.text(240, 160, 'shared bus: one broadcast per miss', cls='ft s')
    for i in range(4): f.wire([(75 + i * 110, 90), (75 + i * 110, 140)], arrow=False)
    f.box(170, 200, 120, 50, 'memory', cls='ox'); f.wire([(230, 140), (230, 200)], arrow=False)
    f.wire([(75, 90), (75, 118)], cls='red'); f.text(85, 118, 'miss', anchor='start', cls='ft r')
    for i in range(1, 4): f.text(75 + i * 110, 120, 'snoop', cls='ft c')
    x0 = 540
    for i in range(4): f.box(x0 + i * 110, 40, 90, 50, f'hart {i} L1', cls='blue')
    f.box(x0 + 110, 180, 200, 70, 'home: L2 + directory', 'presence bits per line: 0110', cls='iris')
    f.wire([(x0 + 45, 90), (x0 + 140, 180)], cls='red'); f.text(x0 + 70, 150, 'miss', cls='ft r')
    f.wire([(x0 + 180, 180), (x0 + 155, 90)], cls='acc'); f.wire([(x0 + 240, 180), (x0 + 265, 90)], cls='acc')
    f.text(x0 + 300, 150, 'probes only to', anchor='start', cls='ft c'); f.text(x0 + 300, 166, 'harts 1 and 2', anchor='start', cls='ft c')
    f.text(240, 290, 'Volume 5 cluster', cls='ft b'); f.text(x0 + 210, 290, 'Volume 6 SoC (soc_l2.sv)', cls='ft b')
    return f.svg()

# ---------------------------------------------------------------- Volume 6
def axich():
    f = Fig('axi', 1000, 330, 'AXI4: five independent channels, each with its own valid/ready handshake. A read is an address on AR and data beats on R; a write is an address on AW, data beats on W and one response on B. IDs let a manager have several transactions in flight and let responses come back in a different order across IDs.')
    f.box(40, 40, 150, 230, 'Manager', '(L2 home)', cls='iris'); f.box(810, 40, 150, 230, 'Subordinate', '(DRAM ctrl)', cls='ox')
    ch = [('AW', 'write address, AWID, len, size, burst', True), ('W', 'write data, strobes, last', True),
          ('B', 'write response, BID', False), ('AR', 'read address, ARID, len', True), ('R', 'read data, RID, resp, last', False)]
    for i, (n, d, fwd) in enumerate(ch):
        y = 64 + i * 46
        if fwd: f.wire([(190, y), (810, y)], cls='acc' if n != 'W' else 'fwd2')
        else: f.wire([(810, y), (190, y)], cls='fwd2' if n == 'R' else 'acc')
        f.text(500, y - 6, f'{n}: {d}', cls='ft s')
    # handshake waveform
    x0, y0 = 240, 290
    f.text(x0 - 10, y0 + 4, 'valid', anchor='end', cls='ft t'); f.text(x0 - 10, y0 + 28, 'ready', anchor='end', cls='ft t')
    f.raw(f'<polyline class="fw wave" points="{x0},{y0+6} {x0+60},{y0+6} {x0+60},{y0-6} {x0+300},{y0-6} {x0+300},{y0+6} {x0+520},{y0+6}"/>')
    f.raw(f'<polyline class="fw wave2" points="{x0},{y0+30} {x0+180},{y0+30} {x0+180},{y0+18} {x0+300},{y0+18} {x0+300},{y0+30} {x0+520},{y0+30}"/>')
    f.wire([(x0 + 240, y0 - 16), (x0 + 240, y0 + 38)], arrow=False, cls='thin dash'); f.text(x0 + 330, y0 + 4, '← transfer: the edge where both are 1', anchor='start', cls='ft c')
    return f.svg()

def storebuf():
    f = Fig('sbf', 1000, 290, 'The store buffer (rtl/soc/soc_sb.sv). A store retires into the FIFO and the core continues; entries drain to the L1 in order. A later load to the same address is served from the youngest matching entry (forwarding). This is why hart 0 can read its own store before hart 1 can see it: total store order, and the relaxed outcome measured by the SB litmus test.')
    f.box(30, 100, 140, 80, 'hart', '(mc_core)', cls='iris')
    for i in range(4):
        f.box(260 + i * 90, 100, 80, 80, f'entry {i}', 'addr, data,\nstrobes' if False else 'addr, data', cls='ox' if i < 3 else '')
    f.text(440, 92, 'FIFO, oldest on the right →', cls='ft t')
    f.wire([(170, 125), (260, 125)]); f.text(215, 117, 'store', cls='ft c')
    f.box(700, 100, 140, 80, 'L1 data cache', 'coherent (MESI)', cls='blue'); f.wire([(620, 140), (700, 140)]); f.text(660, 132, 'drain', cls='ft c')
    f.wire([(170, 160), (240, 160), (240, 220), (560, 220), (560, 180)], cls='fwd2', arrow=False); f.text(400, 238, 'load: search youngest-first; hit → forward', cls='ft c2')
    f.wire([(560, 220), (900, 220), (900, 180)], cls='thin dash'); f.text(905, 236, 'miss in SB → L1', anchor='start', cls='ft t')
    f.wire([(770, 100), (770, 40)], arrow=False, cls='thin'); f.text(770, 32, 'other harts see the store only now', cls='ft s')
    f.text(500, 278, 'FENCE: wait until the buffer is empty.   AMO / LR / SC: drain first, then access the L1.', cls='ft l')
    return f.svg()

def l2mshr():
    f = Fig('mshr', 1020, 390, 'The life of one L2 transaction (one MSHR per requester, rtl/soc/soc_l2.sv). A lookup takes ownership of its set; a hit waits LAT clocks and is granted; a miss back-invalidates the victim (its dirty data goes to the write-back buffer), sends AR with ARID = requester, collects R beats in any order with other transactions, installs and grants. Several MSHRs are in different states at the same time.')
    st = [('R_IDLE', 70, 180, ''), ('lookup', 210, 180, 'iris'), ('R_LAT', 380, 80, 'blue'), ('R_BINV', 380, 280, 'hot'),
          ('R_AR', 540, 280, 'ox'), ('R_R', 720, 280, 'ox'), ('R_READY', 720, 80, 'ok')]
    P = {}
    for n, x, y, c in st: circle(f, x, y, 44, n, c); P[n] = (x, y)
    import math
    def A(a, b, lab='', bend=0, **k):
        (x1, y1), (x2, y2) = P[a], P[b]
        d = math.hypot(x2 - x1, y2 - y1); ux, uy = (x2 - x1) / d, (y2 - y1) / d
        arc(f, x1 + ux * 46, y1 + uy * 46, x2 - ux * 48, y2 - uy * 48, bend, label=lab, **k)
    A('R_IDLE', 'lookup', 'request', ly=-10); A('lookup', 'R_LAT', 'hit'); A('lookup', 'R_BINV', 'miss', bend=-1)
    A('R_BINV', 'R_AR', 'victim out', ly=-12); A('R_AR', 'R_R', 'AR sent', ly=-12); A('R_R', 'R_READY', 'last beat', lx=46)
    A('R_LAT', 'R_READY', 'LAT clocks', ly=-12); f.text(766, 196, 'install in L2', anchor='start', cls='ft c')
    f.wire([(764, 80), (880, 80), (880, 350), (70, 350), (70, 226)], cls='acc'); f.text(480, 344, 'grant to the L1: set released, MSHR free', cls='ft c')
    f.text(900, 150, 'device address:', anchor='start', cls='ft s'); f.text(900, 166, 'lookup → R_IO', anchor='start', cls='ft s'); f.text(900, 182, '→ R_DONE → idle', anchor='start', cls='ft s')
    f.box(470, 160, 150, 44, 'write-back buffer', '4 lines, in order', cls='hot')
    f.wire([(412, 248), (470, 190)], cls='thin dash'); f.wire([(545, 204), (542, 234)], cls='fwd2'); f.text(560, 226, 'line in WBB? forward it', anchor='start', cls='ft c2')
    f.text(500, 376, 'per clock: 1 lookup, 1 probe/grant action, 1 AR, any R beat routed by RID', cls='ft l')
    return f.svg()

def dramorder():
    f = Fig('dord', 1000, 270, 'Three refills in flight with different ARIDs. The DRAM model returns them out of order and interleaves their beats; AXI only requires order within one ID. Each beat goes to the MSHR named by its RID. Write-backs all use one AWID, so they complete in the order the write-back buffer sent them.')
    x0 = 160; dx = 44
    f.text(x0 - 12, 50, 'AR', anchor='end', cls='ft b'); f.text(x0 - 12, 130, 'R', anchor='end', cls='ft b')
    cols = {0: 'blue', 1: 'ok', 2: 'hot'}
    for t, idn in [(0, 0), (1, 1), (2, 2)]: f.box(x0 + t * dx, 32, dx - 4, 30, f'id{idn}', cls=cols[idn])
    beats = [None, None, None, None, 1, 1, 2, 1, 2, 0, 1, 2, 0, 2, 0, 0]
    cnt = {0: 0, 1: 0, 2: 0}
    for t, b in enumerate(beats):
        if b is None: continue
        f.box(x0 + t * dx, 112, dx - 4, 30, f'{b}.{cnt[b]}', cls=cols[b]); cnt[b] += 1
    for t in range(16): f.text(x0 + t * dx + 20, 170, str(t), cls='ft t')
    f.text(x0 + 8 * dx, 192, 'clock', cls='ft s')
    f.text(500, 226, 'beat label id.n: four beats per 16-byte line; id1 finishes first, id0 last, beats of 1 and 2 interleave', cls='ft l')
    f.text(500, 250, 'checked every clock by chk_axi4 (tb/bus_checkers.sv): per-ID order, RLAST on the fourth beat, IDs that were issued', cls='ft l')
    return f.svg()

def dbgstack():
    f = Fig('dbg', 1000, 230, 'The debug path, every layer of it real in this repository: GDB talks to OpenOCD, OpenOCD drives JTAG (here through a remote_bitbang socket into the simulation; on the Arty board through an FTDI probe on Pmod JA), the PULP DTM turns JTAG into DMI accesses, and the Debug Module halts harts, runs abstract commands and accesses memory through the coherent system bus.')
    lay = [('GDB', 'riscv32 gdb'), ('OpenOCD 0.12', 'riscv target'), ('JTAG', 'TCK TMS TDI TDO'), ('DTM', 'dmi_jtag'), ('Debug Module', 'dm_top (PULP)'), ('hart', 'debug mode, dpc, dcsr')]
    for i, (a, b) in enumerate(lay):
        x = 20 + i * 162; f.box(x, 60, 140, 70, a, b, cls=['iris', 'iris', 'ox', 'blue', 'blue', 'ok'][i])
        if i < 5: f.wire([(x + 140, 95), (x + 162, 95)])
    f.text(170, 40, 'host', cls='ft c'); f.text(410, 40, 'cable / socket', cls='ft c'); f.text(740, 40, 'inside the SoC', cls='ft c')
    f.box(668, 160, 140, 50, 'SBA', 'system bus access', cls='blue'); f.wire([(749, 130), (738, 160)])
    f.wire([(808, 185), (900, 185)]); f.text(905, 189, 'L2 home', anchor='start', cls='ft t')
    return f.svg()

def quadspi():
    f = Fig('qspi', 1000, 270, 'Quad output fast read (6Bh). Command and 24-bit address go out on IO0 one bit per clock, eight dummy clocks let the flash turn its outputs on, then data comes back four bits per clock on IO0-IO3. The controller must release IO0 (mosi_oe = 0) from the dummy phase on, or both sides drive it: the testbench fails on that contention.')
    x0 = 120
    segs = [('cmd 6Bh', 8, 'iris'), ('address', 24, 'blue'), ('dummy', 8, ''), ('data ×4', 8, 'ok')]
    x = x0
    for n, c, cls in segs:
        w = c * 9 if n != 'address' else 24 * 9
        f.box(x, 40, w, 30, n, f'{c} clocks', cls=cls, r=2); x += w
    rows = ['IO0', 'IO1', 'IO2', 'IO3']
    for i, r in enumerate(rows): f.text(x0 - 12, 118 + i * 34, r, anchor='end', cls='ft m')
    xe = x0 + 40 * 9
    f.raw(f'<rect class="fill" x="{x0}" y="102" width="{40*9}" height="24"/>'); f.text(x0 + 180, 119, 'driven by the controller (mosi)', cls='ft c')
    f.raw(f'<rect class="fill3" x="{xe}" y="102" width="{8*9}" height="126"/>'); f.text(xe + 36, 246, 'turnaround', cls='ft r')
    f.raw(f'<rect class="fill2" x="{xe+72}" y="102" width="{8*9}" height="126"/>'); f.text(xe + 108, 246, 'flash drives', cls='ft c2')
    f.text(x0 + 180, 186, 'IO1-IO3: pulled up (WP#, HOLD#) until the data phase', cls='ft s')
    f.text(880, 120, 'quad: first word 48 clocks,', anchor='end', cls='ft t'); f.text(880, 140, 'then 8 per sequential word', anchor='end', cls='ft t')
    f.text(880, 170, 'measured XIP: 8,385 → 5,390', anchor='end', cls='ft c2'); f.text(880, 188, 'clocks (sw/soc/spi.c)', anchor='end', cls='ft c2')
    return f.svg()

FIGS.update({'bpred': bpred, 'cacheaddr': cacheaddr, 'ooo': ooo, 'dualissue': dualissue, 'mesi': mesi, 'snoopdir': snoopdir,
             'axich': axich, 'storebuf': storebuf, 'l2mshr': l2mshr, 'dramorder': dramorder, 'dbgstack': dbgstack, 'quadspi': quadspi})
