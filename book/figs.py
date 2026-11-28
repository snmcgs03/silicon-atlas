"""figs.py : every drawn figure in the book, generated as inline SVG.
Wires and boxes may carry on="R I L ..." (instruction classes that use them);
the page script highlights them when the reader picks an instruction."""
from html import escape

class Fig:
    def __init__(self, name, w, h, label):
        self.name, self.w, self.h, self.label, self.o = name, w, h, label, []
    def _on(self, on): return f' data-on="{on}"' if on else ''
    def box(self, x, y, w, h, text='', sub='', cls='', on='', r=4, tx=None, ty=None):
        self.o.append(f'<rect class="fb {cls}"{self._on(on)} x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/>')
        cx = x + w / 2 if tx is None else tx
        cy = y + h / 2 if ty is None else ty
        if text and sub:
            self.text(cx, cy - 3, text, cls='ft b'); self.text(cx, cy + 13, sub, cls='ft s')
        elif text:
            lines = text.split('\n')
            for i, ln in enumerate(lines):
                self.text(cx, cy + 4 + (i - (len(lines) - 1) / 2) * 15, ln, cls='ft b')
        return self
    def text(self, x, y, s, anchor='middle', cls='ft', on=''):
        self.o.append(f'<text class="{cls}"{self._on(on)} x="{x}" y="{y}" text-anchor="{anchor}">{escape(s)}</text>')
        return self
    def wire(self, pts, on='', arrow=True, cls=''):
        d = ' '.join(f'{x},{y}' for x, y in pts)
        m = f' marker-end="url(#{self.name}-a)"' if arrow else ''
        self.o.append(f'<polyline class="fw {cls}"{self._on(on)} points="{d}"{m}/>')
        return self
    def dot(self, x, y, on=''):
        self.o.append(f'<circle class="fd"{self._on(on)} cx="{x}" cy="{y}" r="3.2"/>')
        return self
    def mux(self, x, y, w, h, on='', label=''):
        s = 8
        self.o.append(f'<polygon class="fb mux"{self._on(on)} points="{x},{y} {x+w},{y+s} {x+w},{y+h-s} {x},{y+h}"/>')
        if label: self.text(x + w / 2, y - 6, label, cls='ft c')
        return self
    def hmux(self, x, y, w, h, on='', label=''):
        s = 8
        self.o.append(f'<polygon class="fb mux"{self._on(on)} points="{x},{y} {x+w},{y} {x+w-s},{y+h} {x+s},{y+h}"/>')
        if label: self.text(x + w + 6, y + h / 2 + 4, label, anchor='start', cls='ft c')
        return self
    def raw(self, s): self.o.append(s); return self
    def svg(self):
        return (f'<svg class="fig" id="fig-{self.name}" viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.label)}">'
                f'<defs><marker id="{self.name}-a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                f'<path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker></defs>' + ''.join(self.o) + '</svg>')

ALLI = 'R I L S B J JR U UA'

def datapath():
    f = Fig('dp', 1000, 610, 'Single-cycle RV32I datapath: program counter, instruction memory, register file, immediate generator, ALU, data memory and the three multiplexers that choose the next pc, the ALU inputs and the write-back value.')
    # next-pc mux and PC
    f.hmux(36, 190, 90, 26, on=ALLI, label='pc_sel')
    f.wire([(81, 216), (81, 270)], on=ALLI)
    f.box(60, 270, 42, 70, 'PC', on=ALLI)
    f.wire([(102, 305), (140, 305)], on=ALLI); f.dot(120, 305, on=ALLI)
    f.text(121, 298, 'pc', cls='ft l')
    # +4 adder
    f.wire([(120, 305), (120, 120), (150, 120)], on=ALLI)
    f.box(150, 100, 56, 40, '+ 4', on=ALLI)
    f.wire([(206, 120), (222, 120), (222, 44), (81, 44), (81, 190)], on='R I L S B U UA')
    f.dot(222, 44, on='J JR'); f.text(150, 38, 'pc + 4', cls='ft l')
    f.wire([(222, 44), (905, 44), (905, 285), (930, 285)], on='J JR')
    # instruction memory
    f.box(140, 250, 110, 130, 'Instruction\nmemory', on=ALLI)
    f.wire([(250, 305), (275, 305)], on=ALLI, arrow=False); f.text(263, 244, 'instr', cls='ft l')
    f.wire([(275, 84), (275, 480)], on=ALLI, arrow=False, cls='bus')
    for y, on in [(84, ALLI), (255, 'R I L S B JR'), (285, 'R S B'), (345, 'R I L J JR U UA'), (480, 'I L S B J JR U UA')]:
        f.wire([(275, y), (310 if y != 84 else 300, y)], on=on); f.dot(275, y, on=on)
    f.box(300, 62, 130, 44, 'Decode / control', on=ALLI)
    # register file
    f.box(310, 230, 130, 160, '', on='R I L S B J JR U UA')
    f.text(434, 310, 'Register', anchor='end', cls='ft b'); f.text(434, 326, 'file', anchor='end', cls='ft b')
    for y, lab in [(255, 'rs1 19:15'), (285, 'rs2 24:20'), (345, 'rd  11:7'), (372, 'data')]: f.text(316, y + 4, lab, anchor='start', cls='ft t')
    f.text(375, 224, 'reg_write', cls='ft c')
    # immediate generator
    f.box(310, 458, 130, 44, 'Imm gen', '[31:7]', on='I L S B J JR U UA')
    # rs1 value
    f.wire([(440, 250), (520, 250)], on='R I L S JR'); f.dot(460, 250, on='B')
    f.text(446, 243, 'rs1 value', anchor='start', cls='ft l')
    f.wire([(460, 250), (460, 160), (500, 160)], on='B')
    # rs2 value
    f.wire([(440, 335), (520, 335)], on='R'); f.dot(475, 335, on='B S')
    f.text(446, 328, 'rs2', anchor='start', cls='ft l')
    f.wire([(475, 335), (475, 180), (500, 180)], on='B')
    f.wire([(475, 335), (475, 410), (720, 410)], on='S')
    # branch compare
    f.box(500, 148, 96, 44, 'Compare', on='B')
    f.wire([(596, 170), (625, 170), (625, 120)], on='B'); f.text(631, 135, 'taken? → pc_sel', anchor='start', cls='ft c')
    # pc to A mux and target adder
    f.wire([(120, 305), (120, 530), (490, 530), (490, 270), (520, 270)], on='UA'); f.dot(120, 530, on=''); f.dot(490, 530, on='B J')
    f.wire([(490, 530), (565, 530), (565, 505), (580, 505)], on='B J')
    f.text(200, 524, 'pc', cls='ft l')
    # imm
    f.wire([(440, 480), (580, 480)], on='B J'); f.dot(505, 480, on='I L S JR U UA')
    f.wire([(505, 480), (505, 365), (520, 365)], on='I L S JR U UA'); f.text(452, 473, 'imm', anchor='start', cls='ft l')
    # muxes and ALU
    f.mux(520, 235, 22, 70, on='R I L S JR U UA', label='a_sel'); f.text(516, 294, '0', anchor='end', cls='ft t')
    f.mux(520, 320, 22, 60, on='R I L S JR U UA', label='')
    f.text(531, 396, 'b_sel', cls='ft c')
    f.wire([(542, 270), (580, 270)], on='R I L S JR U UA'); f.wire([(542, 350), (580, 350)], on='R I L S JR U UA')
    f.box(580, 240, 80, 140, 'ALU', on='R I L S JR U UA'); f.text(620, 233, 'alu_op', cls='ft c')
    f.wire([(660, 310), (720, 310)], on='L S'); f.dot(700, 310, on='R I JR U UA')
    f.text(664, 303, 'result', anchor='start', cls='ft l')
    f.wire([(700, 310), (700, 235), (880, 235), (880, 320), (930, 320)], on='R I U UA'); f.dot(700, 235, on='JR')
    f.wire([(700, 235), (700, 22), (106, 22), (106, 190)], on='JR'); f.text(420, 16, 'jalr target = (rs1 + imm) with bit 0 cleared', cls='ft l')
    # target adder
    f.box(580, 468, 70, 48, '+', on='B J')
    f.wire([(650, 492), (680, 492), (680, 565), (22, 565), (22, 160), (56, 160), (56, 190)], on='B J')
    f.text(400, 559, 'branch / jal target = pc + imm', cls='ft l')
    # data memory
    f.box(720, 260, 120, 170, 'Data\nmemory', on='L S')
    f.text(726, 314, 'addr', anchor='start', cls='ft t'); f.text(726, 414, 'write data', anchor='start', cls='ft t')
    f.text(780, 253, 'mem_read  mem_write', cls='ft c')
    f.wire([(840, 355), (930, 355)], on='L'); f.text(846, 348, 'read data', anchor='start', cls='ft l')
    # write-back mux
    f.mux(930, 265, 22, 110, on='R I L J JR U UA', label='wb_sel')
    f.wire([(952, 320), (978, 320), (978, 592), (292, 592), (292, 372), (310, 372)], on='R I L J JR U UA')
    f.text(640, 586, 'write-back value → rd', cls='ft l')
    return f.svg()

def stack():
    f = Fig('stack', 820, 300, 'How the abstraction layers stack: C source, assembly, machine code, the ISA boundary, then microarchitecture and logic gates.')
    rows = [('C source', 'sum = sum + a[i];', ''), ('Assembly', 'add  a0, a0, t1', ''), ('Machine code', '0x00650533', ''),
            ('ISA: the contract', 'registers, memory, instruction encodings and their effect', 'isa'),
            ('Microarchitecture', 'single-cycle, 5-stage pipeline, out-of-order ...', ''), ('Logic and circuits', 'adders, muxes, flip-flops, transistors', '')]
    for i, (a, b, c) in enumerate(rows):
        y = 14 + i * 46
        f.box(20, y, 180, 36, a, cls=c); f.box(210, y, 400, 36, '', cls=c); f.text(410, y + 23, b, cls='ft m' if i < 3 else 'ft')
    f.text(625, 78, 'software', anchor='start', cls='ft l'); f.text(625, 261, 'hardware', anchor='start', cls='ft l')
    f.wire([(620, 20), (620, 140)], arrow=False, cls='brace'); f.wire([(620, 204), (620, 284)], arrow=False, cls='brace')
    f.text(625, 175, '← this book, Part II', anchor='start', cls='ft c'); f.text(625, 220, '← Part III', anchor='start', cls='ft c')
    return f.svg()

def cycle():
    f = Fig('cyc', 760, 250, 'The fetch, decode, execute loop: the pc addresses memory, the instruction is decoded, registers are read, the ALU computes, results are written and the pc advances.')
    xs = [20, 170, 320, 470, 620]
    labs = [('1 Fetch', 'read memory[pc]'), ('2 Decode', 'split the 32 bits'), ('3 Read', 'get rs1, rs2'), ('4 Execute', 'ALU or memory'), ('5 Commit', 'write rd, update pc')]
    for x, (a, b) in zip(xs, labs):
        f.box(x, 40, 124, 60, a, b)
    for x in xs[:-1]: f.wire([(x + 124, 70), (x + 150, 70)])
    f.wire([(682, 100), (682, 135), (82, 135), (82, 100)]); f.text(382, 129, 'next instruction', cls='ft l')
    f.box(20, 170, 124, 60, 'pc', '32 bits', cls='st'); f.box(170, 170, 274, 60, 'x0 ... x31', '32 registers × 32 bits', cls='st'); f.box(470, 170, 274, 60, 'memory', '2³² bytes, one address each', cls='st')
    f.text(382, 162, 'the complete state of an RV32I machine', cls='ft c')
    return f.svg()

def signext():
    f = Fig('sx', 830, 190, 'Sign extension copies the top bit of a 12-bit immediate into the 20 new upper bits, which keeps its value.')
    def row(y, bits, hi, title):
        f.text(14, y + 16, title, anchor='start', cls='ft b')
        for i, b in enumerate(bits):
            x = 150 + i * 17 + (i // 4) * 2
            cls = 'bitc hi' if i < hi else 'bitc'
            f.raw(f'<rect class="{cls}" x="{x}" y="{y}" width="16" height="22" rx="2"/>')
            f.text(x + 8, y + 16, b, cls='ft m')
    f.text(14, 26, 'imm = -3', anchor='start', cls='ft l')
    f.text(150 + 20 * 17 + 10, 26, '12 bits in the instruction', anchor='start', cls='ft l')
    b12 = '111111111101'
    for i, b in enumerate(b12):
        x = 150 + (i + 20) * 17 + ((i + 20) // 4) * 2
        f.raw(f'<rect class="bitc{" sg" if i == 0 else ""}" x="{x}" y="36" width="16" height="22" rx="2"/>'); f.text(x + 8, 52, b, cls='ft m')
    f.wire([(150 + 20 * 17 + 10 + 8, 60), (150 + 20 * 17 + 18, 84), (160, 84), (160, 100)], cls='acc'); f.text(330, 79, 'copy bit 11 into bits 31..12', cls='ft c')
    row(104, '1' * 20 + b12, 20, 'sign-extended')
    f.text(722, 120, '= -3', anchor='start', cls='ft b')
    row(146, '0' * 20 + b12, 20, 'zero-extended')
    f.text(722, 162, '= 4093', anchor='start', cls='ft b')
    return f.svg()

def endian():
    f = Fig('end', 720, 150, 'The word 0x12345678 stored at address 0x100 in little-endian order: byte 0x78 at 0x100, 0x56 at 0x101, 0x34 at 0x102, 0x12 at 0x103.')
    f.text(20, 38, 'sw  writes', anchor='start', cls='ft'); f.box(110, 16, 150, 36, '0x12 34 56 78', cls='st')
    f.text(20, 108, 'memory', anchor='start', cls='ft')
    for i, (b, a) in enumerate([('78', '0x100'), ('56', '0x101'), ('34', '0x102'), ('12', '0x103')]):
        x = 110 + i * 90
        f.box(x, 86, 84, 36, '0x' + b); f.text(x + 42, 140, a, cls='ft t')
    f.wire([(245, 54), (245, 68), (152, 68), (152, 84)], cls='acc'); f.text(480, 38, 'least significant byte', anchor='start', cls='ft c'); f.text(480, 54, 'goes to the lowest address', anchor='start', cls='ft c')
    f.text(480, 108, 'lbu from 0x100 reads 0x78', anchor='start', cls='ft l')
    return f.svg()

def frame():
    f = Fig('frm', 760, 330, 'Stack frames during a nested call: the stack grows toward lower addresses; each function owns the region between its entry sp and its current sp.')
    f.text(120, 20, 'higher addresses', cls='ft l'); f.text(120, 322, 'lower addresses', cls='ft l')
    rows = [("caller's frame", '', 'st'), ('saved ra', 'sp + 12', ''), ('saved s0', 'sp + 8', ''), ('saved s1', 'sp + 4', ''), ('local / padding', 'sp + 0', ''), ('free (next callee)', '', 'ghost')]
    for i, (a, b, c) in enumerate(rows):
        y = 34 + i * 44
        f.box(30, y, 180, 40, a, cls=c)
        if b: f.text(222, y + 25, b, anchor='start', cls='ft m')
    f.wire([(330, 78), (300, 78)], cls='acc'); f.text(336, 82, 'sp on entry', anchor='start', cls='ft c')
    f.wire([(330, 254), (300, 254)], cls='acc'); f.text(336, 258, 'sp after  addi sp, sp, -16', anchor='start', cls='ft c')
    f.wire([(14, 80), (14, 250)], cls='acc'); f.text(330, 300, 'the stack grows toward lower addresses', anchor='start', cls='ft c')
    f.text(440, 130, 'this function\'s frame: 16 bytes', anchor='start', cls='ft b')
    f.text(440, 150, 'allocated in the prologue,', anchor='start', cls='ft'); f.text(440, 168, 'released in the epilogue,', anchor='start', cls='ft'); f.text(440, 186, 'sp is back where it started on return', anchor='start', cls='ft')
    return f.svg()

def memmap():
    f = Fig('mm', 720, 330, 'Typical memory layout of a running program: text at the bottom, then read-only data, data, bss, a heap that grows up and a stack that grows down from the top.')
    rows = [('stack', 'grows down; sp points here', 46), ('', '', 54), ('heap', 'grows up; malloc', 40), ('.bss', 'globals that start as zero', 36), ('.data', 'initialised globals', 36), ('.rodata', 'constants, string literals', 36), ('.text', 'instructions', 46)]
    y = 16
    for a, b, h in rows:
        f.box(170, y, 200, h, a, cls='ghost' if not a else ('isa' if a == '.text' else ''))
        if b: f.text(384, y + h / 2 + 4, b, anchor='start', cls='ft')
        y += h + 2
    f.text(160, 30, 'high', anchor='end', cls='ft t'); f.text(160, 312, 'low', anchor='end', cls='ft t')
    f.wire([(270, 66), (270, 88)], cls='acc'); f.wire([(270, 116), (270, 94)], cls='acc')
    f.text(500, 300, 'pc points into .text', anchor='start', cls='ft c')
    return f.svg()

def toolchain():
    f = Fig('tc', 980, 240, 'From C source to a running program: the compiler produces assembly, the assembler an object file, the linker an executable and the loader a memory image.')
    st = [('main.c', 'C source'), ('main.s', 'assembly'), ('main.o', 'object file'), ('prog.elf', 'executable'), ('memory', 'running program')]
    tools = ['compiler', 'assembler', 'linker', 'loader']
    for i, (a, b) in enumerate(st):
        x = 20 + i * 196
        f.box(x, 70, 130, 56, a, b, cls='st')
        if i < 4:
            f.wire([(x + 130, 98), (x + 196, 98)]); f.text(x + 163, 118, tools[i], cls='ft c')
    notes = ['picks instructions,\nassigns registers', 'encodes each line,\nleaves holes for\nunknown addresses', 'merges .o files,\nassigns addresses,\nfills the holes', 'copies segments,\nsets pc to the\nentry point']
    for i, n in enumerate(notes):
        for k, ln in enumerate(n.split('\n')): f.text(20 + i * 196 + 163, 158 + k * 16, ln, cls='ft')
    f.box(510, 8, 150, 32, 'start.o, libc.a', cls='ghost'); f.wire([(585, 40), (585, 94)], cls='acc')
    return f.svg()

def pipeline():
    f = Fig('pl', 1000, 470, 'Five-stage pipeline: IF, ID, EX, MEM and WB separated by four pipeline registers, with forwarding paths from EX/MEM and MEM/WB back to the ALU inputs, a redirect path from EX to the pc and a hazard unit that can stall the pc and IF/ID.')
    names = ['IF', 'ID', 'EX', 'MEM', 'WB']; xs = [20, 215, 420, 640, 835]; ws = [150, 160, 170, 150, 140]
    for n, x, w in zip(names, xs, ws):
        f.raw(f'<rect class="stage" x="{x}" y="60" width="{w}" height="330" rx="6"/>'); f.text(x + w / 2, 52, n, cls='ft b')
    for x, n in [(178, 'IF/ID'), (383, 'ID/EX'), (598, 'EX/MEM'), (798, 'MEM/WB')]:
        f.box(x, 80, 24, 290, '', cls='preg'); f.text(x + 12, 404, n, cls='ft t')
    # IF
    f.box(34, 200, 40, 60, 'PC'); f.box(92, 180, 76, 100, 'Instr\nmemory'); f.wire([(74, 230), (92, 230)]); f.wire([(168, 230), (178, 230)])
    f.box(92, 110, 50, 34, '+4'); f.wire([(83, 230), (83, 127), (92, 127)], arrow=True); f.dot(83, 230)
    # ID
    f.wire([(202, 230), (228, 230)]); f.box(228, 170, 96, 120, 'Register\nfile'); f.box(228, 310, 96, 40, 'Imm gen'); f.box(228, 100, 96, 44, 'Decode')
    f.wire([(324, 230), (383, 230)]); f.wire([(324, 330), (383, 330)]); f.wire([(324, 122), (383, 122)])
    # EX
    f.mux(430, 170, 20, 60); f.mux(430, 250, 20, 60); f.wire([(407, 190), (430, 190)]); f.wire([(407, 270), (430, 270)])
    f.box(480, 180, 70, 120, 'ALU'); f.wire([(450, 200), (480, 200)]); f.wire([(450, 280), (480, 280)]); f.wire([(550, 240), (598, 240)])
    f.box(468, 100, 96, 44, 'Branch\ncompare')
    # MEM
    f.wire([(622, 240), (655, 240)]); f.box(655, 180, 110, 120, 'Data\nmemory'); f.wire([(765, 240), (798, 240)])
    f.wire([(640, 240), (640, 340), (798, 340)]); f.dot(640, 240)
    # WB
    f.mux(850, 210, 20, 150); f.wire([(822, 240), (850, 240)]); f.wire([(822, 340), (850, 340)])
    f.wire([(870, 285), (905, 285), (905, 440), (212, 440), (212, 270), (228, 270)]); f.text(590, 434, 'write-back: data, rd and reg_write travel back to the register file', cls='ft l')
    # forwarding
    f.wire([(632, 240), (632, 330), (440, 330), (440, 304)], cls='fwd'); f.dot(632, 240)
    f.wire([(888, 285), (888, 420), (418, 420), (418, 215), (430, 215)], cls='fwd2'); f.dot(888, 285)
    f.text(536, 324, 'forward EX/MEM', cls='ft c'); f.text(650, 414, 'forward MEM/WB', cls='ft c2')
    # redirect and stall
    f.wire([(516, 100), (516, 26), (54, 26), (54, 200)], cls='red'); f.text(285, 20, 'taken branch or jump: new pc, and flush IF/ID and ID/EX', cls='ft r')
    f.box(238, 356, 116, 28, 'Hazard unit', cls='ghost'); f.wire([(238, 370), (190, 370)], cls='red', arrow=True)
    f.text(120, 374, 'stall', cls='ft r')
    return f.svg()

def trapflow():
    f = Fig('tf', 1000, 300, 'Trap sequence: the interrupted program, the five things hardware does when it takes a trap, the software handler, and what MRET restores.')
    f.box(14, 110, 150, 70, 'Running code', 'pc = 0x8000_0124', cls='st')
    f.box(220, 30, 300, 230, '', cls='isa')
    f.text(370, 54, 'Hardware, in one step', cls='ft b')
    for i, s in enumerate(['mepc   ← pc of the instruction', 'mcause ← reason code', 'mtval  ← bad address / instruction', 'MPIE ← MIE, then MIE ← 0', 'pc     ← mtvec']):
        f.text(236, 86 + i * 34, s, anchor='start', cls='ft m')
    f.box(576, 110, 180, 70, 'Handler (software)', 'save, read mcause, act', cls='st')
    f.box(812, 30, 174, 230, '', cls='isa'); f.text(899, 54, 'mret', cls='ft b')
    for i, s in enumerate(['pc   ← mepc', 'MIE  ← MPIE', 'MPIE ← 1']): f.text(828, 100 + i * 34, s, anchor='start', cls='ft m')
    f.wire([(164, 145), (220, 145)]); f.wire([(520, 145), (576, 145)]); f.wire([(756, 145), (812, 145)])
    f.wire([(899, 260), (899, 284), (89, 284), (89, 180)]); f.text(490, 278, 'execution resumes exactly where it stopped', cls='ft l')
    f.text(192, 136, 'trap', cls='ft r')
    return f.svg()

def irqgate():
    f = Fig('ig', 840, 200, 'Interrupt gating: each pending bit in mip is ANDed with its enable bit in mie, the results are ORed, and the OR is ANDed with the global mstatus.MIE bit to decide whether to take an interrupt.')
    for i, (p, e) in enumerate([('mip.MEIP', 'mie.MEIE'), ('mip.MSIP', 'mie.MSIE'), ('mip.MTIP', 'mie.MTIE')]):
        y = 22 + i * 54
        f.text(100, y + 8, p, anchor='end', cls='ft m'); f.text(100, y + 30, e, anchor='end', cls='ft m')
        f.wire([(106, y + 4), (150, y + 4)], arrow=False); f.wire([(106, y + 26), (150, y + 26)], arrow=False)
        f.box(150, y - 6, 54, 42, 'AND'); f.wire([(204, y + 15), (300, y + 15), (300, 69 + (i - 1) * 16), (340, 69 + (i - 1) * 16)], arrow=False)
    f.box(340, 40, 60, 58, 'OR'); f.wire([(400, 69), (480, 69)], arrow=False)
    f.text(474, 122, 'mstatus.MIE', anchor='end', cls='ft m'); f.wire([(440, 100), (440, 89), (480, 89)], arrow=False)
    f.box(480, 52, 60, 54, 'AND'); f.wire([(540, 79), (610, 79)]); f.text(618, 83, 'take interrupt', anchor='start', cls='ft b')
    f.text(618, 103, 'before the next instruction', anchor='start', cls='ft l')
    return f.svg()

def hazard_fwd():
    f = Fig('hz', 900, 210, 'Pipeline timing of sub followed by and, or: the sub result is forwarded from the end of EX to the EX stage of the next two instructions, so no cycle is lost.')
    ins = ['sub  x2, x1, x3', 'and  x12, x2, x5', 'or   x13, x6, x2', 'add  x14, x2, x2']
    st = ['IF', 'ID', 'EX', 'MEM', 'WB']
    for c in range(8): f.text(260 + c * 76 + 34, 20, f'cycle {c + 1}', cls='ft t')
    for i, s in enumerate(ins):
        y = 34 + i * 44; f.text(20, y + 22, s, anchor='start', cls='ft m')
        for k, n in enumerate(st):
            f.box(260 + (i + k) * 76, y, 68, 32, n, cls='stg ' + n.lower())
    f.wire([(260 + 2 * 76 + 68, 50), (260 + 3 * 76, 94)], cls='fwd'); f.wire([(260 + 3 * 76 + 68, 50), (260 + 4 * 76, 138)], cls='fwd2')
    f.text(585, 72, 'EX/MEM → EX', anchor='start', cls='ft c'); f.text(650, 116, 'MEM/WB → EX', anchor='start', cls='ft c2')
    f.text(260, 200, 'the add reads x2 from the register file: sub writes it in the first half of cycle 5, add reads in the second half', anchor='start', cls='ft l')
    return f.svg()

FIGS = {'datapath': datapath, 'stack': stack, 'cycle': cycle, 'signext': signext, 'endian': endian, 'frame': frame,
        'memmap': memmap, 'toolchain': toolchain, 'pipeline': pipeline, 'trapflow': trapflow, 'irqgate': irqgate, 'hazard': hazard_fwd}
