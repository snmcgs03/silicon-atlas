"""figs2.py : figures for Volumes 2-4. Registered into figs.FIGS on import."""
from figs import Fig, FIGS

def mcfsm():
    f = Fig('mcfsm', 1000, 420, 'State machine of the multi-cycle reference core: FETCH, ACCESS, WALK, EXEC, DIV, FPU, VEC and AMOW, with the transitions between them.')
    f.box(30, 140, 130, 64, 'FETCH', 'interrupt? else start', cls='st')
    f.box(250, 140, 150, 64, 'ACCESS', 'one memory access', cls='st')
    f.box(250, 20, 150, 64, 'WALK', 'read one PTE', cls='isa')
    f.box(500, 140, 130, 64, 'EXEC', 'decode + execute', cls='st')
    f.box(720, 20, 130, 50, 'DIV', '33 clocks')
    f.box(720, 86, 130, 50, 'FPU', '1 to 60 clocks')
    f.box(720, 214, 130, 56, 'VEC', 'one element per step')
    f.box(720, 310, 130, 50, 'AMOW', 'write new value')
    f.wire([(160, 172), (250, 172)]); f.text(205, 164, 'IF1', cls='ft c')
    f.wire([(300, 140), (300, 84)]); f.text(292, 116, 'translate', anchor='end', cls='ft c')
    f.wire([(350, 84), (350, 140)]); f.text(358, 116, 'leaf found', anchor='start', cls='ft c')
    f.wire([(400, 52), (430, 52), (430, 30), (400, 30)]); f.text(436, 44, 'next level', anchor='start', cls='ft l')
    f.wire([(400, 160), (500, 160)]); f.text(450, 152, 'instruction', cls='ft c')
    f.wire([(500, 190), (400, 190)]); f.text(450, 210, 'ld / st / AMO', cls='ft c')
    f.wire([(325, 204), (325, 236), (360, 236), (360, 204)]); f.text(366, 232, 'IF2', anchor='start', cls='ft l')
    f.wire([(630, 160), (680, 160), (680, 45), (720, 45)]); f.text(676, 40, 'DIV/REM', anchor='end', cls='ft c')
    f.wire([(680, 111), (720, 111)]); f.text(676, 106, 'F, D', anchor='end', cls='ft c')
    f.wire([(630, 194), (680, 194), (680, 242), (720, 242)]); f.text(676, 236, 'V', anchor='end', cls='ft c')
    f.wire([(785, 270), (785, 290), (385, 290), (385, 204)]); f.text(585, 284, 'VLOAD / VSTORE: one access per element, then back', cls='ft c')
    f.wire([(325, 236), (325, 335), (720, 335)]); f.text(520, 329, 'AMO: old value read', cls='ft c')
    ret = 'ft c2'
    f.wire([(850, 45), (940, 45), (940, 400), (95, 400), (95, 204)])
    for y in (111, 242, 335): f.wire([(850, y), (940, y)], arrow=False)
    f.wire([(630, 178), (940, 178)], arrow=False); f.text(785, 172, 'ALU, branch, CSR, xRET', cls=ret)
    f.text(520, 394, 'instruction retired (or trap taken): next fetch', cls=ret)
    f.text(95, 112, 'trap at any point:', cls='ft r'); f.text(95, 128, 'pc = trap vector', cls='ft r')
    return f.svg()

def mulsplit():
    f = Fig('mulsplit', 900, 190, 'A 32 by 32 bit multiply produces 64 bits. MUL returns the low 32 bits; MULH, MULHU and MULHSU return the high 32 bits for signed by signed, unsigned by unsigned and signed by unsigned operands.')
    f.box(40, 30, 160, 44, 'rs1', '32 bits', cls='preg'); f.text(225, 58, '×', cls='ft b')
    f.box(250, 30, 160, 44, 'rs2', '32 bits', cls='preg')
    f.wire([(410, 52), (470, 52)])
    f.box(470, 30, 200, 44, 'high 32', 'depends on signedness', cls='isa')
    f.box(670, 30, 200, 44, 'low 32', 'same for all', cls='st')
    f.text(570, 104, 'MULH (s×s)', cls='ft m'); f.text(570, 124, 'MULHU (u×u)', cls='ft m'); f.text(570, 144, 'MULHSU (s×u)', cls='ft m')
    f.text(770, 104, 'MUL', cls='ft m'); f.text(770, 128, 'one instruction for all three', cls='ft l')
    f.text(670, 20, '64-bit product', cls='ft c')
    f.text(140, 120, 'mulh  a1, a2, a3', cls='ft m'); f.text(140, 140, 'mul   a0, a2, a3', cls='ft m')
    f.text(140, 164, 'recommended order: fusable pair', cls='ft l')
    return f.svg()

def lrsc():
    f = Fig('lrsc', 1000, 270, 'Two harts increment the same counter with LR/SC. Hart 1 loses its reservation when hart 0 stores to the same address first, so its SC fails, returns 1, and it retries with the new value.')
    f.text(20, 40, 'Hart 0', anchor='start', cls='ft b'); f.text(20, 200, 'Hart 1', anchor='start', cls='ft b')
    f.wire([(90, 36), (980, 36)], arrow=True, cls='brace'); f.wire([(90, 196), (980, 196)], arrow=True, cls='brace')
    f.text(530, 262, 'time', cls='ft l')
    ev0 = [(110, 'lr.w t0, (a0)', 'reads 5, reserves'), (290, 'addi t0, t0, 1', ''), (440, 'sc.w t1, t0, (a0)', 'succeeds: t1 = 0, mem = 6')]
    ev1 = [(200, 'lr.w t0, (a0)', 'reads 5, reserves'), (380, 'addi t0, t0, 1', ''), (600, 'sc.w t1, t0, (a0)', 'fails: t1 = 1, no store'), (800, 'lr.w t0, (a0)', 'retry: reads 6')]
    for x, s, n in ev0:
        f.box(x, 50, 150, 30, s, cls='st'); f.text(x + 75, 98, n, cls='ft s')
    for x, s, n in ev1:
        f.box(x, 150, 150 if x != 800 else 150, 30, s, cls='st' if 'fail' not in n else ''); f.text(x + 75, 140, n, cls='ft s' if 'fail' not in n else 'ft r')
    f.wire([(515, 80), (515, 120), (650, 120), (650, 150)], cls='red'); f.text(585, 114, 'store to the reserved address breaks hart 1 reservation', cls='ft r')
    f.box(430, 220, 130, 26, 'memory: 5 → 6', cls='isa')
    return f.svg()

def vregs():
    f = Fig('vregs', 1000, 330, 'Vector register file: 32 registers of VLEN bits. With SEW=32 and VLEN=128 each register holds 4 elements. LMUL groups registers: with LMUL=4, v8 names v8 to v11 and holds 16 elements.')
    for i in range(16):
        x = 30 + (i % 8) * 118; y = 30 + (i // 8) * 58
        f.box(x, y, 110, 44, f'v{i}', cls='st' if i < 8 else '')
    f.text(500, 22, 'v0 … v31, each VLEN bits (the next 16 are not drawn)', cls='ft l')
    f.box(30, 150, 470, 46, '', cls='isa')
    for k in range(4):
        f.box(36 + k * 115, 156, 108, 34, f'element {3 - k}', cls='')
    f.text(265, 214, 'one register, VLEN = 128, SEW = 32: VLEN/SEW = 4 elements', cls='ft s')
    f.box(540, 150, 430, 46, '', cls='isa')
    for k in range(4):
        f.box(546 + k * 106, 156, 100, 34, f'v{8 + 3 - k}', cls='st')
    f.text(755, 214, 'LMUL = 4: "v8" means v8..v11 → 16 elements', cls='ft s')
    f.text(500, 252, 'VLMAX = LMUL × VLEN / SEW        vl = min(AVL, VLMAX)  (set by vsetvli)', cls='ft m')
    f.text(500, 282, 'elements past vl are the tail; mask bits in v0 can turn individual elements off', cls='ft l')
    f.text(500, 306, 'register numbers in a group must be a multiple of LMUL (v8 is fine for LMUL=4, v9 is not)', cls='ft l')
    return f.svg()

def stripmine():
    f = Fig('stripmine', 1000, 200, 'Strip-mining: a loop over n = 11 elements with VLMAX = 4 runs three times, processing 4, 4 and 3 elements; vsetvli returns the count each time so no scalar clean-up loop is needed.')
    for i in range(11):
        f.box(40 + i * 60, 40, 54, 36, f'x[{i}]', cls='st' if i < 4 else 'isa' if i < 8 else 'preg')
    f.text(155, 100, 'pass 1: vl = 4', cls='ft c'); f.text(395, 100, 'pass 2: vl = 4', cls='ft c2'); f.text(605, 100, 'pass 3: vl = 3', cls='ft c')
    f.text(500, 140, 'vsetvli t0, a0, e32, m1   # t0 = min(a0, VLMAX)', cls='ft m')
    f.text(500, 164, '...work on t0 elements...;  a0 -= t0;  pointers += 4·t0;  bnez a0, loop', cls='ft m')
    f.text(860, 62, 'same binary on', anchor='start', cls='ft l'); f.text(860, 80, 'any VLEN', anchor='start', cls='ft l')
    return f.svg()

def nanbox():
    f = Fig('nanbox', 900, 150, 'NaN-boxing: when a 32-bit single is held in a 64-bit f register (the D extension), the upper 32 bits are all ones, so the 64-bit pattern is a quiet NaN if read as a double.')
    f.box(40, 40, 400, 46, 'bits 63..32 = 0xFFFF_FFFF', 'all ones', cls='preg')
    f.box(440, 40, 400, 46, 'bits 31..0 = the single', 'e.g. 0x3FC0_0000 = 1.5', cls='st')
    f.text(440, 116, 'fa0 = 0xFFFF_FFFF_3FC0_0000: a valid single, and a NaN as a double', cls='ft m')
    f.text(440, 140, 'an f register that is not properly boxed reads as the canonical NaN when used as a single', cls='ft l')
    return f.svg()

def fpline():
    f = Fig('fpline', 1000, 170, 'The binary32 number line: zero, subnormals evenly spaced near zero, normal numbers whose spacing doubles at every power of two, the largest finite value, and infinity.')
    f.wire([(40, 70), (960, 70)], arrow=True)
    marks = [(60, '0'), (130, '2⁻¹²⁶'), (260, '2⁻¹²⁵'), (440, '1'), (560, '2'), (800, '2¹²⁷'), (900, '≈3.4·10³⁸'), (950, '∞')]
    for x, s in marks:
        f.wire([(x, 62), (x, 78)], arrow=False); f.text(x, 98, s, cls='ft m')
    for k in range(8): f.wire([(60 + k * 9, 66), (60 + k * 9, 74)], arrow=False)
    f.text(95, 40, 'subnormals: equal steps', cls='ft c')
    for k in range(12): f.wire([(440 + k * 10, 66), (440 + k * 10, 74)], arrow=False)
    for k in range(6): f.wire([(560 + k * 20, 66), (560 + k * 20, 74)], arrow=False)
    f.text(520, 40, 'normals: spacing doubles at each power of two', cls='ft c')
    f.text(500, 140, 'between 1 and 2 there are 2²³ singles, spaced 2⁻²³ ≈ 1.19·10⁻⁷ apart (machine epsilon)', cls='ft l')
    return f.svg()

def vecunit():
    f = Fig('vecunit', 1000, 420, 'Block diagram of the element-serial vector unit: decode and legality checks, a sequencer, the 512-byte vector register file with element and mask read ports, integer, divide and estimate units, the core\'s shared FPU, and element memory accesses made through the core\'s ACCESS state.')
    f.box(30, 24, 190, 64, 'Decode + legality', 'vtype vl vstart VS FS frm')
    f.box(30, 130, 190, 84, 'Sequencer', 'IDLE RUN DIVW FPUW MEMW FIN')
    f.text(125, 232, 'idx, field, acc, count', cls='ft l')
    f.text(125, 300, 'x / f result, fflags, vxsat', cls='ft l'); f.text(125, 318, 'to the core at FIN', cls='ft l')
    f.box(300, 90, 210, 170, 'Vector registers', '32 x 128 bits = 512 bytes', cls='isa', ty=130)
    for i, t in enumerate(['A: vs2[i] (or [src], index)', 'B: vs1[i] / x[rs1] / imm / f[rs1]', 'D: vd[i] (macc, store data)', 'masks: v0[i] vs2[i] vs1[i] vd']):
        f.text(405, 172 + 20 * i, t, cls='ft l')
    units = [(20, 'Integer + fixed point', '1 element / clock'), (84, 'Divider', '33 clocks / element'),
             (148, 'rec7 / rsqrt7', 'tables, 1 clock'), (212, 'FPU (the core\'s, shared)', '1 to 60 clocks / element')]
    for y, t, sub in units:
        f.box(620, y, 200, 52, t, sub)
        f.wire([(580, y + 26), (620, y + 26)])
        f.wire([(820, y + 26), (900, y + 26)], arrow=False)
    f.wire([(510, 120), (580, 120)], arrow=False); f.wire([(580, 46), (580, 238)], arrow=False)
    f.text(545, 112, 'operands', cls='ft c')
    f.box(620, 300, 200, 56, 'Core ACCESS', 'translate, PMP, 1 element')
    f.wire([(510, 245), (550, 245), (550, 328), (620, 328)]); f.text(556, 290, 'address,', anchor='start', cls='ft l'); f.text(556, 306, 'store data', anchor='start', cls='ft l')
    f.wire([(820, 328), (900, 328)], arrow=False)
    f.wire([(900, 46), (900, 395), (405, 395), (405, 260)]); f.text(650, 389, 'result: one element, or one mask bit, or the accumulator', cls='ft c2')
    f.wire([(220, 172), (300, 172)]); f.text(260, 164, 'index', cls='ft c')
    f.wire([(125, 88), (125, 130)])
    return f.svg()

FIGS.update({'vecunit': vecunit, 'mcfsm': mcfsm, 'mulsplit': mulsplit, 'lrsc': lrsc, 'vregs': vregs, 'stripmine': stripmine,
             'nanbox': nanbox, 'fpline': fpline})

def privstack():
    f = Fig('privstack', 1000, 300, 'Privilege stack: user applications in U mode call the operating system through the ABI; the OS in S mode calls the firmware or hypervisor through the SBI; M mode firmware owns the hardware.')
    f.box(40, 20, 200, 50, 'Application', 'U mode', cls='st'); f.box(260, 20, 200, 50, 'Application', 'U mode', cls='st')
    f.box(40, 100, 420, 50, 'Operating system kernel', 'S mode', cls='isa')
    f.box(40, 180, 420, 50, 'Firmware (SBI implementation, e.g. OpenSBI)', 'M mode', cls='preg')
    f.box(40, 250, 420, 36, 'Hardware: harts, memory, CLINT, PLIC, devices')
    for x in (140, 360): f.wire([(x, 70), (x, 100)])
    f.text(470, 90, 'ABI: system calls (ECALL from U)', anchor='start', cls='ft c')
    f.wire([(250, 150), (250, 180)]); f.text(470, 170, 'SBI: supervisor binary interface (ECALL from S)', anchor='start', cls='ft c')
    f.box(560, 20, 180, 50, 'App', 'VU mode', cls='st'); f.box(760, 20, 180, 50, 'App', 'VU mode', cls='st')
    f.box(560, 100, 380, 40, 'Guest OS', 'VS mode', cls='isa')
    f.box(560, 150, 380, 30, 'Hypervisor (HS mode)', cls='isa')
    f.box(560, 190, 380, 30, 'Firmware (M mode)', cls='preg')
    f.text(750, 248, 'with the H extension: a second stack inside', cls='ft l'); f.text(750, 266, 'the first, so a guest OS runs unmodified', cls='ft l')
    return f.svg()

def sv32():
    f = Fig('sv32', 1000, 380, 'Sv32 translation of virtual address 0x0040_0010: VPN[1] = 1 indexes the root table found through satp, its entry points to a leaf table, VPN[0] = 0 indexes that, and the leaf PTE PPN joined with the 12-bit offset gives the physical address.')
    f.box(40, 20, 170, 40, 'VPN[1] = 0x001', '10 bits: 31..22', cls='preg'); f.box(210, 20, 170, 40, 'VPN[0] = 0x000', '10 bits: 21..12', cls='st')
    f.box(380, 20, 140, 40, 'offset = 0x010', '12 bits', cls='isa')
    f.text(280, 12, 'virtual address 0x0040_0010', cls='ft c')
    f.box(40, 110, 170, 40, 'satp', 'MODE=1, PPN=root', cls='preg')
    f.box(260, 100, 200, 120, '', cls=''); f.text(360, 118, 'root table (4 KiB)', cls='ft b')
    f.box(275, 150, 170, 26, 'PTE[1]: V, no R/W/X', cls='st'); f.text(360, 206, 'pointer to next level', cls='ft l')
    f.box(520, 100, 200, 120, ''); f.text(620, 118, 'leaf table (4 KiB)', cls='ft b')
    f.box(535, 150, 170, 26, 'PTE[0]: V R W X U A D', cls='isa'); f.text(620, 206, 'PPN of the data page', cls='ft l')
    f.wire([(210, 130), (260, 130)]); f.wire([(125, 60), (125, 90), (300, 90), (300, 150)])
    f.wire([(445, 163), (520, 140)]); f.wire([(295, 60), (295, 80), (560, 80), (560, 150)])
    f.box(760, 140, 210, 46, 'physical address', 'PPN : offset', cls='isa')
    f.wire([(705, 163), (760, 163)]); f.wire([(450, 60), (450, 70), (865, 70), (865, 140)])
    f.text(500, 262, 'root PTE address = satp.PPN × 4096 + VPN[1] × 4', cls='ft m')
    f.text(500, 286, 'leaf PTE address = PTE[1].PPN × 4096 + VPN[0] × 4', cls='ft m')
    f.text(500, 310, 'physical address = leaf PTE.PPN × 4096 + offset', cls='ft m')
    f.text(500, 340, 'a PTE with R or X set at the root level is a 4 MiB megapage: PA = PPN[1] : VPN[0] : offset', cls='ft l')
    return f.svg()

def bootflow():
    f = Fig('bootflow', 1000, 200, 'Boot flow of a typical RISC-V Linux system: ROM code, first-stage loader, OpenSBI in M mode, U-Boot in S mode, then the Linux kernel, each stage loading the next.')
    stages = [('Boot ROM', 'M · ZSBL', 'preg'), ('First-stage loader', 'M · FSBL / SPL', 'preg'), ('OpenSBI', 'M · stays resident', 'preg'),
              ('U-Boot', 'S · finds the kernel', 'isa'), ('Linux', 'S · then user space', 'isa')]
    for i, (a, b, c) in enumerate(stages):
        x = 20 + i * 196
        f.box(x, 40, 170, 60, a, b, cls=c)
        if i: f.wire([(x - 26, 70), (x, 70)])
    f.text(500, 130, 'each stage initialises a little more (clocks, DRAM, devices) and loads the next from flash, disk or network', cls='ft l')
    f.text(500, 156, 'the device tree (or ACPI tables) describing the hardware is passed along in a1', cls='ft l')
    f.text(500, 182, 'after boot, OpenSBI remains in M mode and answers the kernel\'s SBI calls', cls='ft c')
    return f.svg()

def plic():
    f = Fig('plic', 1000, 290, 'PLIC: interrupt sources set pending bits gated by gateways; for each hart context the enabled pending source with the highest priority above the threshold raises the external interrupt line; the handler claims it, services it and completes it.')
    for i, s in enumerate(['UART (id 10)', 'Ethernet (id 8)', 'GPIO (id 3)']):
        f.box(20, 30 + i * 60, 150, 40, s, cls='st'); f.wire([(170, 50 + i * 60), (230, 50 + i * 60)])
    f.box(230, 20, 200, 180, ''); f.text(330, 40, 'gateways + pending', cls='ft b')
    for i in range(3): f.text(330, 72 + i * 50, f'pending[{[10, 8, 3][i]}], priority {[5, 2, 7][i]}', cls='ft m')
    f.wire([(430, 110), (500, 110)])
    f.box(500, 40, 230, 140, ''); f.text(615, 62, 'per context (hart 0, S mode)', cls='ft b')
    f.text(615, 92, 'enable bits', cls='ft m'); f.text(615, 118, 'threshold = 4', cls='ft m'); f.text(615, 144, 'max(priority) > threshold?', cls='ft m')
    f.wire([(730, 110), (800, 110)]); f.box(800, 85, 180, 50, 'SEIP to hart 0', 'external interrupt', cls='isa')
    f.text(500, 236, 'handler: id = read claim register (highest pending, clears its pending bit) … service … write id to complete', cls='ft m')
    f.text(500, 262, 'priority 0 means never; sources with priority ≤ threshold are masked for that context', cls='ft l')
    return f.svg()

def twostage():
    f = Fig('twostage', 1000, 210, 'Two-stage address translation with the H extension: a guest virtual address is translated by the guest page tables (vsatp) to a guest physical address, which the hypervisor page tables (hgatp) translate to the host physical address. Every guest page-table access is itself translated.')
    f.box(30, 70, 170, 50, 'guest virtual', 'GVA', cls='st'); f.box(320, 70, 170, 50, 'guest physical', 'GPA', cls='isa')
    f.box(610, 70, 170, 50, 'host physical', 'HPA', cls='preg')
    f.wire([(200, 95), (320, 95)]); f.text(260, 86, 'VS-stage', cls='ft c'); f.text(260, 140, 'vsatp: guest OS tables', cls='ft l')
    f.wire([(490, 95), (610, 95)]); f.text(550, 86, 'G-stage', cls='ft c'); f.text(550, 140, 'hgatp: hypervisor tables', cls='ft l')
    f.text(500, 180, 'a TLB miss in a guest can take up to 15 memory accesses with Sv39 + Sv39x4 (every VS-stage PTE address is a GPA too)', cls='ft l')
    f.text(890, 92, 'guest page fault', cls='ft r'); f.text(890, 110, 'causes 20, 21, 23', cls='ft r')
    return f.svg()

FIGS.update({'privstack': privstack, 'sv32': sv32, 'bootflow': bootflow, 'plic': plic, 'twostage': twostage})
