#!/usr/bin/env python3
"""build.py : build the Silicon Atlas web site.

  index.html     the catalogue: a searchable map of every topic, its depth and its evidence
  vol1.html ...  one self-contained page per volume

Every check failure stops the build (see build_lib.py for the custom tags and the checks).
Test evidence on the catalogue comes from the result files the test runners write:
  build/mc_all.txt     tests/run_mc_tests.sh   (multi-cycle core)
  build/vol1_tests.txt tests/run_riscv_tests.sh (Volume 1 cores)
  build/fpu_testfloat.txt tests/run_fpu_testfloat.sh, build/fp_random.txt tests/run_fp_random.sh (FPU)
  build/vector_tests.txt tests/run_vector_tests.sh, build/v_random.txt and build/v_random_vm.txt tests/run_v_random.sh (vector unit)
  build/arch_test.txt  tests/act/run_arch_test.py (riscv-arch-test against Sail)
  build/riscv_dv.txt   tests/run_riscv_dv.sh (riscv-dv random programs against Spike)
"""
import re, sys, html, json, pathlib
import build_lib as L
import catalog
import sitepages as plat
import prereq

BOOK_NAME = "Silicon Atlas"
TAGLINE = "From one transistor to a verified SoC, RISC-V inside: the executable chip-design book"
AUTHOR = "Shashank Nadig M"
SITE = "https://silicon-atlas.pages.dev/"
VOLS = [
    dict(n=0, short="Fundamentals", title="Fundamentals", sub="From one transistor to a working computer: devices, CMOS, logic, arithmetic, timing, memories, HDL, verification and the chip flow", march="rv32i_zicsr",
         proof="Every circuit block is synthesizable RTL with a self-checking test; the inverter and adder numbers are measured",
         checked="ngspice 42, Verilator, Yosys 0.33"),
    dict(n=1, short="Foundations", title="Foundations", sub="From the first bit to a working, pipelined core", march="rv32i_zicsr",
         proof="Both Volume 1 cores pass the official rv32ui tests"),
    dict(n=2, short="Extensions", title="The Extensions", sub="M, A, C, B, F, D, V, RV64 and everything ratified since", march="rv32imafdc_zicsr_zifencei_zba_zbb_zbc_zbs_zicond",
         proof="217 riscv-tests, 424 compliance tests against Sail, 4.2 million TestFloat vectors"),
    dict(n=3, short="Privileged", title="The Privileged Architecture", sub="Modes, traps, virtual memory, protection, booting an OS", march="rv32imac_zicsr_zifencei",
         proof="A mini kernel boots on the RTL and prints what QEMU prints"),
    dict(n=4, short="Micro-arch", title="Microarchitecture", sub="Making it fast and proving it right: prediction, caches, out-of-order, verification, the frontier", march="rv32imac_zicsr_zifencei",
         proof="riscv-arch-test, riscv-dv and lock-step co-simulation on the reference core"),
    dict(n=5, short="Multi-core", title="Multi-core", sub="From one hart to many: memory models, coherence, synchronization, interrupts, and a coherent cluster you can run", march="rv32ima_zicsr",
         proof="riscv-tests on 2 and 4 harts, random multi-hart programs, five checkers on every clock"),
    dict(n=6, short="SoC", title="The SoC", sub="Store buffers, a shared directory L2, AXI and APB, PLIC, UART, GPIO, boot ROM and coherent DMA: a complete system", march="rv32ima_zicsr_zifencei",
         proof="Boots from flash on 2 and 4 harts; riscv-tests, random programs and device tests with eight checkers on every clock"),
    dict(n=7, short="DSP and comms", title="DSP and Communications", sub="Sampling, the FFT in hardware, fixed-point filters and CORDIC, modulation, coding, OFDM, 5G NR, MIMO, radar and SDR", march="rv32i_zicsr",
         proof="FFT, FIR, CORDIC and CRC RTL tested against numpy and zlib; BER, coding gain, OFDM, radar and beam patterns measured",
         checked="numpy, scipy, zlib, Verilator"),
    dict(n=8, short="Accelerators", title="Accelerators: GPU, NPU, TPU", sub="Roofline, data-parallel machines, GPUs and SIMT, systolic arrays and NPUs, quantisation, transformers in hardware, FPGAs, CGRAs and HLS", march="rv32i_zicsr",
         proof="An INT8 systolic-array matrix engine tested against numpy; roofline and quantisation measured",
         checked="numpy, Verilator"),
    dict(n=9, short="Analog", title="Analog, Mixed-Signal and Clocks", sub="The transistor as an amplifier, op-amps, references and regulators, ADCs and DACs, oscillators, PLLs and jitter, I/O and ESD", march="rv32i_zicsr", proof="OTA, bandgap and LDO measured in ngspice; SAR ADC mismatch, sigma-delta SNR and PLL lock simulated", checked="ngspice 42, numpy"),
    dict(n=10, short="Interfaces", title="High-Speed Interfaces", sub="SerDes lanes, channels and equalisation, line coding and BIST, PCIe/CXL/UCIe, DRAM PHYs, and the everyday buses", march="rv32i_zicsr", proof="8b/10b and PRBS RTL tested exhaustively; a 56 Gb/s NRZ and PAM4 link simulated with FFE and DFE", checked="Verilator, numpy"),
    dict(n=11, short="Power & Safety", title="Low Power, Security and Safety", sub="Power techniques and UPF for this SoC, root of trust and secure boot, side channels, ISO 26262 with lock-step and ECC, aging", march="rv32i_zicsr", proof="SHA-256 RTL equals hashlib on 259 messages; lock-step and SECDED fault-injected; AES key recovered by CPA; UPF checked against the RTL", checked="Verilator, numpy, hashlib"),
    dict(n=12, short="Physical Design", title="Physical Design and Tape-out", sub="The SKY130 PDK, synthesis to real cells, place and route, sign-off, scan and ATPG, and a Tiny Tapeout project ready to submit", march="rv32i_zicsr", proof="13 blocks synthesised to SKY130 HD and timed; Atlas-8 passes gate-level simulation, scan insertion and ATPG (99.9 % test coverage)", checked="Yosys, sv2v, Icarus, Python STA and ATPG"),
    dict(n=13, short="EDA Inside", title="Inside the EDA Tools", sub="Logic minimisation, BDD equivalence checking, static timing, placement and routing, each implemented in Python and run on this repository", march="rv32i_zicsr", proof="Quine-McCluskey exact on 300 functions; ripple and Kogge-Stone netlists proved equal by BDD and a mutant caught; SECDED netlist placed and routed with zero overflow", checked="Python, numpy, Yosys netlists"),
    dict(n=14, short="Software", title="Embedded Software and the Road to Linux", sub="Bare-metal start-up and drivers, a preemptive RTOS tested on the RTL SoC, the boot chain and device tree, and what Linux needs", march="rv32ima_zicsr", proof="Atlas RTOS passes its tests on the RTL SoC and QEMU; OpenSBI boots both harts in RTL simulation; device tree compiles", checked="Verilator, QEMU, clang, dtc"),
    dict(n=15, short="Emerging", title="Emerging Hardware", sub="GAA, backside power and 3D integration; analog in-memory computing, photonic meshes, qubit control and neuromorphic chips, each with a model that runs", march="rv32i_zicsr", proof="Crossbar, MZI-mesh, transmon and LIF models run and check against closed forms", checked="numpy, scikit-learn"),
    dict(n=16, short="Practice", title="Practice, Economics and Review", sub="Engineering practice, die cost and chiplet economics, four case-study SoCs, a cheat sheet per volume, a glossary and the quiz bank", march="rv32i_zicsr", proof="Cost and yield models computed; quiz bank of every Check-yourself question generated from the book", checked="Python"),
    dict(n=17, short="Verification", title="Design Verification", sub="Plans and metrics, SystemVerilog for testbenches, constrained random and coverage, assertions and formal, a layered testbench, UVM, the register layer, DPI models, SoC verification and sign-off", march="rv32i_zicsr",
         proof="The data-type, class, process and layered-testbench examples run on Verilator; the testbench catches a planted bug; the FIFO properties are proved by Yosys and refuted on the buggy FIFO",
         checked="Verilator 5.020, Yosys 0.33"),
    dict(n=18, short="Protocols", title="Protocols", sub="APB, AHB, AXI4, AXI-Stream, ACE and CHI; UART, SPI and QSPI, I2C and I3C, CAN, JTAG; USB, Ethernet, PCIe transactions, DDR and MIPI", march="rv32i_zicsr",
         proof="Signal-level rules for each protocol; the building blocks are Proving Ground problems graded by formal proof",
         checked="Proving Ground (Yosys)"),
    dict(n=19, short="Timing", title="Static Timing Analysis", sub="The timing graph, cell and wire delay, every timing check, clocks and I/O in SDC, exceptions, corners and on-chip variation, signal integrity, modes, latches and multiple clocks, reading reports, closure and sign-off", march="rv32i_zicsr",
         proof="Worked reports and constraints; the STA algorithm itself runs in Volume 13 and on SKY130 in Volume 12",
         checked="OpenSTA (Volume 12), Python (Volume 13)"),
    dict(n=20, short="DFT", title="Design for Test", sub="Test economics and fault models, scan and ATPG, at-speed test and clock control, compression, test points, memory and logic BIST, JTAG and IJTAG, diagnosis, in-system test and the tester", march="rv32i_zicsr",
         proof="Fault simulation, March tests, LFSR and MISR blocks are Proving Ground problems graded by formal proof; the yield and defect-level tables are computed",
         checked="Proving Ground (Yosys), Python"),
    dict(n=21, short="Implementation", title="Physical Implementation", sub="Floorplanning, the power grid with IR and EM, placement, clock tree synthesis, routing, timing closure, physical verification, hierarchical and low-power implementation, sign-off and tape-out", march="rv32i_zicsr",
         proof="Every step runs on SKY130 in the Workbench's place-and-route tool and in Volume 12",
         checked="OpenROAD flow (SKY130), KLayout"),
    dict(n=22, short="Mixed-signal", title="Analog and Mixed-Signal Design", sub="gm/ID sizing, noise, stability and compensation, matching and layout, converter specifications, SAR, sigma-delta, pipeline and interleaved ADCs, PLL design, real-number models, calibration, sensors and analog IP integration", march="rv32i_zicsr",
         proof="Noise, converter and loop numbers computed; analog building blocks simulated with ngspice in the Workbench",
         checked="ngspice, Python"),
    dict(n=23, short="Formal & compliance", title="Formal Verification and Protocol Compliance", sub="How model checkers prove properties, writing and converging formal properties, equivalence checking, formal apps, CDC and RDC, formal sign-off, verification IP and certification, AXI rules as properties and coherence protocols", march="rv32i_zicsr",
         proof="Properties are proved and refuted by Yosys formal on Proving Ground designs and their mutants",
         checked="Proving Ground (Yosys SBY-style BMC and induction)"),
    dict(n=24, short="Security & crypto", title="Hardware Security and Cryptography", sub="Primitives and security strength, SHA-256 and SHA-512, HMAC and key derivation, AES-128 and AES-256, RSA and elliptic curves, TRNG and DRBG, OTP, fuses, PUFs and key storage, secure boot end to end, post-quantum cryptography, side channels, the crypto subsystem and certification", march="rv32i_zicsr",
         proof="SHA-2 and AES round functions, key expansion, OTP, lifecycle, anti-rollback, entropy health tests and an ML-KEM NTT butterfly are Proving Ground problems graded by formal proof; the SHA-256 core of Volume 11 is tested against hashlib",
         checked="Proving Ground (Yosys), Python hashlib"),
    dict(n=25, short="Above RTL", title="Above RTL: HLS and Hardware Generators", sub="Why design above RTL, scheduling, binding and pipelining, C++ HLS in industry, Google XLS and DSLX, procs and channels, a CRC-32 worked from DSLX to gates, Chisel and CIRCT, SpinalHDL, Amaranth and other generators, verifying generated RTL with cocotb and equivalence, choosing an entry language, and a complete open-source laptop lab", march="rv32i_zicsr",
         proof="Every DSLX example runs through XLS v0.0.0-11580-ga4435354f with its tests passing; the generated Verilog passes cocotb tests on Icarus against Python models; DSLX problems in the Proving Ground are proved equivalent to XLS output with Yosys",
         checked="Google XLS v0.0.0-11580-ga4435354f, Yosys, Icarus Verilog 12, cocotb 2.1, Amaranth 0.5"),
    dict(n=26, short="Emulation to Production", title="From Emulation to Production", sub="Hardware emulation, FPGA prototyping, software before silicon, the bring-up lab, silicon debug, characterisation and shmoo plots, qualification (JEDEC, AEC-Q100), yield ramp, test cost and production", march="rv32i_zicsr",
         proof="Procedures and standards as published; qualification test list against the JEDEC and AEC documents named in the sources",
         checked="JEDEC JESD22 test methods, AEC-Q100, Accellera SCE-MI"),
    dict(n=27, short="PDK and Libraries", title="PDKs, Libraries and Memory IP", sub="What a PDK contains, standard-cell library design, characterisation and Liberty (NLDM, CCS, LVF), SRAM bitcells, macros and compilers, I/O libraries and analog IP, choosing, buying and integrating IP", march="rv32i_zicsr",
         proof="Library structure checked against the open SKY130 and GF180MCU PDKs and their libraries",
         checked="SkyWater SKY130 and GF180MCU open PDKs, Liberty format reference"),
    dict(n=28, short="Architecture", title="Architecture, Performance Modelling and NoCs", sub="How architects decide, workload characterisation, Amdahl, Little and queueing, roofline, gem5 and SystemC/TLM, a trace-driven cache model, design-space exploration, specifications, performance validation, NoC topologies, routers, flow control, deadlock and QoS", march="rv32i_zicsr",
         proof="The cache and queueing experiments run as printed (examples/perf/); queue results agree with M/M/1 theory and Little's law",
         checked="Python 3 models in examples/perf, SystemC IEEE 1666, gem5 documentation"),
    dict(n=29, short="Power and Package", title="Power, Package and Integrity", sub="Power analysis from estimates to sign-off, IR drop and electromigration, power and thermal budgets, packages from wire bond to flip chip, advanced packaging and chiplets, signal integrity, the power-delivery network and target impedance, thermal design", march="rv32i_zicsr",
         proof="Worked numbers (junction temperature, target impedance) computed in the text",
         checked="Black's equation, published package and bonding pitches, UCIe 2.0 and 3.0"),
    dict(n=30, short="Functional Safety", title="Functional Safety", sub="ISO 26262 for semiconductors, hazards and ASILs, decomposition, hardware metrics (SPFM, LFM, PMHF), safety mechanisms, lockstep, FMEDA and dependent-failure analysis, fault injection, safety element out of context and the safety manual, other industries and safety with security", march="rv32i_zicsr",
         proof="Metric targets and ASIL tables as given in ISO 26262:2018; three safety mechanisms in the Proving Ground graded by formal proof",
         checked="ISO 26262:2018 parts 5, 9 and 11, IEC 61508, ISO/SAE 21434"),
    dict(n=31, short="Linux on the SoC", title="Linux on a RISC-V SoC", sub="RV32 Linux booted on QEMU with OpenSBI and a minimal init, the SoC's device tree, kernel configuration and Buildroot, GPIO and watchdog drivers for this SoC, booting and debugging early boot, the Advanced Interrupt Architecture, the RISC-V IOMMU, and porting Zephyr and FreeRTOS", march="rv32i_zicsr",
         proof="OpenSBI 1.5.1 and Linux 6.12 (rv32_defconfig) built here and booted on QEMU's RV32 virt machine to a user-space init; the SoC device tree compiles with dtc; both drivers compile as modules against the same kernel",
         checked="Linux 6.12, OpenSBI 1.5.1, QEMU 8.2 (Ubuntu 24.04), dtc 1.7, GCC riscv64-linux-gnu 13"),
    dict(n=32, short="RTL Quality", title="RTL Quality and Tape-out", sub="RTL coding guidelines, lint with a real Verilator run, CDC and RDC as a sign-off flow, design reviews and checklists, version control and continuous integration for hardware, the tape-out checklist, ECOs, spare cells and steppings", march="rv32i_zicsr",
         proof="The lint example runs as printed with Verilator 5.020; the fixed version lints clean",
         checked="Verilator 5.020"),
]
HERE, REPO = L.HERE, L.REPO
import os
DRAFT = bool(os.environ.get("DRAFT"))   # DRAFT=1: allow references to chapters not written yet
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Lato:wght@700;900&family=Plus+Jakarta+Sans:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400&display=swap" rel="stylesheet">')

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48]

DATA_FILES = {"spice": "vol0_spice.json", "ppa": "vol0_ppa.json", "dsp": "vol7_rtl.json", "comms": "vol7_comms.json", "acc": "vol8.json", "ana": "vol9.json", "ser": "vol10.json", "sec": "vol11.json", "pd": "vol12.json", "eda": "vol13.json", "emb": "vol14.json", "emg": "vol15.json", "prac": "vol16.json", "fv": "formal.json", "pw": "power.json", "mb": "mbist.json", "perf": "perf.json", "eco": "eco.json", "bud": "budget.json", "ig": "integ.json", "sg": "socgen.json", "dv": "dv.json"}
def data_value(m):
    """<data k="spice:inv.nml"/> -> the measured number from book/data/vol0_spice.json"""
    try:
        v = json.loads((HERE / "data" / DATA_FILES[m.group(1)]).read_text())
        for k in m.group(2).split("."): v = v[int(k)] if isinstance(v, list) else v[k]
        return f"{v:,}" if isinstance(v, int) else str(v)
    except Exception as e:
        L.problems.append(f"data tag {m.group(0)}: {e!r}"); return "?"

def pre_strip(cid):
    if cid not in prereq.PRE:
        L.problems.append(f"chapter {cid}: no entry in book/prereq.py"); return ""
    ids, know = prereq.PRE[cid]
    if not ids and not know: return ""
    links = " ".join(f'<a href="@{i}">@@T:{i}@@</a>' for i in ids)
    return (f'<div class="prereq"><span class="pk">Before you read</span>{links}'
            + (f'<span class="pa">Assumes: {html.escape(know)}</span>' if know else "") + '</div>')

# forward links: chapters in OTHER volumes that build on this one (reverse of prereq.PRE) + prereq.SEE pairs
_VOL_OF = {}
for _f in sorted(HERE.glob("vol*/*.html")):
    for _i in re.findall(r'<chapter [^>]*id="([^"]+)"', _f.read_text()):
        _VOL_OF[_i] = int(_f.parent.name[3:])
_NEXT = {}
for _c, (_ids, _) in prereq.PRE.items():
    for _i in _ids:
        if _VOL_OF.get(_i) is not None and _VOL_OF.get(_c) is not None and _VOL_OF[_c] > _VOL_OF[_i]:
            _NEXT.setdefault(_i, []).append(_c)
for _a, _b in getattr(prereq, "SEE", []):
    for _x, _y in ((_a, _b), (_b, _a)):
        if _x in _VOL_OF and _y in _VOL_OF:
            if _y not in _NEXT.setdefault(_x, []): _NEXT[_x].append(_y)
        else:
            L.problems.append(f"prereq.SEE: unknown chapter {_x if _x not in _VOL_OF else _y}")

def next_strip(cid):
    ids = sorted(_NEXT.get(cid, []), key=lambda i: (_VOL_OF[i], i))[:6]
    if not ids: return ""
    links = " ".join(f'<a href="@{i}"><span class="vv">Vol {_VOL_OF[i]}</span>@@T:{i}@@</a>' for i in ids)
    return f'<div class="prereq next"><span class="pk">Where this leads</span>{links}</div>'

def build_volume(v):
    L.CUR_MARCH[0] = v["march"]
    parts = sorted((HERE / f"vol{v['n']}").glob("*.html"))
    body = "\n".join(p.read_text() for p in parts)
    toc, num, cur_ch = [], [0], [None]
    part_re = r'<part n="([^"]+)" title="([^"]+)">(.*?)</part>'
    def both(m):
        if m.group(0).startswith("<part"):
            mm = re.match(part_re, m.group(0), flags=re.S)
            toc.append(("part", mm.group(1), mm.group(2)))
            return (f'<div class="part navy-bg hud" id="v{v["n"]}-part-{mm.group(1).lower()}"><div class="pn">Part {mm.group(1)}</div>'
                    f'<h2>{mm.group(2)}</h2><p>{mm.group(3).strip()}</p></div>')
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(0)))
        if a.get("n"): label = a["n"]
        else: num[0] += 1; label = str(num[0])
        toc.append(("ch", a["id"], a["title"], label))
        return f'<section class="ch" id="{a["id"]}"><h2><span class="num">{label}</span>{a["title"]}</h2>' + pre_strip(a["id"])
    body = re.sub(r'(<chapter [^>]*id="([^"]+)"[^>]*>)(.*?)</chapter>', lambda m: m.group(1) + m.group(3) + next_strip(m.group(2)) + "</chapter>", body, flags=re.S)
    body = re.sub(part_re + r'|<chapter [^>]*>', both, body, flags=re.S).replace("</chapter>", "</section>")
    body = re.sub(r'<data k="(\w+):([\w.]+)"/>', data_value, body)
    body = re.sub(r'<fig name="(\w+)">(.*?)</fig>', L.fig, body, flags=re.S)
    body = re.sub(r'<bits ([^>]*?)/>', L.bits, body)
    body = re.sub(r'<asm([^>]*)>(.*?)</asm>', L.asm, body, flags=re.S)
    body = re.sub(r'<code ([^>]*)>(.*?)</code\s*>', lambda m: L.code(m) if 'lang=' in m.group(1) else m.group(0), body, flags=re.S)
    body = re.sub(r'<include ([^>]*?)/>', L.include, body)
    body = re.sub(r'<enc i="([^"]*)"(?: march="([^"]*)")?/>', L.enc, body)

    # Give every h3 an id (chapter id + heading) so the search can deep-link to it.
    heads, chap = [], [None]
    def h3(m):
        if m.group(0).startswith("<section"):
            chap[0] = re.search(r'id="([^"]+)"', m.group(0)).group(1); return m.group(0)
        attrs, text = m.group(1), m.group(2)
        if "id=" in attrs: hid = re.search(r'id="([^"]+)"', attrs).group(1)
        else: hid = f"{chap[0]}--{slug(re.sub('<[^>]+>', '', text))}"; attrs += f' id="{hid}"'
        heads.append((hid, re.sub("<[^>]+>", "", text), chap[0]))
        return f"<h3{attrs}>{text}</h3>"
    body = re.sub(r'<section class="ch" id="[^"]+">|<h3([^>]*)>(.*?)</h3>', h3, body, flags=re.S)
    return body, toc, heads, num[0]

def vol_hero(v):
    words = v["title"].split(" ", 1)
    t = f'<span>{html.escape(words[0])}</span>' + (f'<span class="gold-text">{html.escape(words[1])}</span>' if len(words) > 1 else "")
    nparts = sum(1 for x in v["toc"] if x[0] == "part")
    return (f'<header class="vhero navy-bg on-navy"><div class="vhero-in"><div><span class="pillk">{BOOK_NAME} &#183; Volume {v["n"]} of 0-{max(w["n"] for w in VOLS)}</span>'
            f'<h1>{t}</h1><p class="sub">{html.escape(v["sub"])}.</p><div class="diamond left"><i></i></div></div>'
            f'<div class="card hud"><dl><div><dt>Chapters</dt><dd class="big">{v["nch"]} <small style="font-size:14px;color:#93a3c0">in {nparts} parts</small></dd></div>'
            f'<div><dt>Verified</dt><dd>{html.escape(v["proof"])}</dd></div>'
            f'<div><dt>Author</dt><dd>{AUTHOR}</dd></div><div><dt>Source</dt><dd><a href="{L.GH}" target="_blank" rel="noopener" style="color:#c9b8ff">github.com/snmcgs03/silicon-atlas &#8599;</a></dd></div><div><dt>Checked against</dt><dd>{v.get("checked", "RISC-V ISA manuals 20260120")}</dd></div></dl></div></div></header>')

def nav_html(v, toc):
    out = [f'<nav class="toc" aria-label="Contents"><a class="brand" href="index.html">{BOOK_NAME}'
           f'<small>Volume {v["n"]} · {v["title"]}</small></a>',
           '<div class="vols">' + "".join(
               f'<a href="vol{w["n"]}.html"{" class=cur" if w["n"] == v["n"] else ""} title="{w["title"]}">{w["n"]}</a>' for w in VOLS if not w.get("empty"))
           + '<a href="index.html" title="Catalogue: every topic">&#9638;</a></div>'
           + '<div class="sitelinks"><a href="tracks.html">Routes</a><a href="lab.html">Proving Ground</a><a href="interviews.html">Interview Room</a><a href="playground.html">Workbench</a><a href="start.html">Legend</a></div>'
           + f'<a class="srclink" href="{L.GH}" target="_blank" rel="noopener">Source code on GitHub &#8599;</a>']
    open_ol = False
    for t in toc:
        if t[0] == "part":
            if open_ol: out.append("</ol>")
            out.append(f"<h4>Part {t[1]} · {t[2]}</h4><ol>"); open_ol = True
        else:
            if t[3] == "A" and v["n"] == 1:
                out.append("</ol><h4>Reference</h4><ol>")
            elif not open_ol:
                out.append("<ol>"); open_ol = True
            out.append(f'<li><a href="#{t[1]}"><span class="n">{t[3]}</span><span>{t[2]}</span></a></li>')
    out.append("</ol></nav>")
    return "".join(out)

ACTIVITY_JS = r"""(function(){const g=k=>{try{return JSON.parse(localStorage.getItem(k)||'null')}catch(e){return null}},p=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}};
const d=new Date().toISOString().slice(0,10),D=g('atlas.days')||{};D[d]=(D[d]||0)+1;p('atlas.days',D);
const m=location.pathname.match(/\/vol(\d+)(?:\.html)?$/);if(!m)return;const v=+m[1],R=g('atlas.read')||{};let t0=Date.now(),last=null;
const hs=[...document.querySelectorAll('section.ch h3[id]')].filter(h=>!/^Check yourself/.test(h.textContent.trim()));if(!hs.length)return;
const io=new IntersectionObserver(es=>{for(const e of es){if(!e.isIntersecting&&e.boundingClientRect.top<0&&Date.now()-t0>4000){const k='vol'+v+'.html#'+e.target.id;if(!R[k]){R[k]=Date.now();p('atlas.read',R);}}
 if(e.isIntersecting){last=e.target;const s=e.target.closest('section.ch'),h2=s&&s.querySelector('h2');p('atlas.last',{v:v,id:e.target.id,lt:e.target.textContent.trim(),ct:h2?h2.textContent.replace(/^\d+/,'').trim():'',t:Date.now()});}}},{threshold:0});
hs.forEach(h=>io.observe(h));})();"""

WIDGET_TAG = '<script src="widgets.js" defer></script>'
WDG_MARK = 'class="wdg"'
THEMES = [("", "System", "light or dark, as your device", "#f6f7fb", "#081226", "#8f6cf5"),
    ("iris", "Iris", "the default: paper white and iris", "#f6f7fb", "#0b1a33", "#8f6cf5"),
    ("midnight", "Midnight", "the default, after dark", "#081226", "#0e1d38", "#74b3ff"),
    ("wafer", "Wafer", "cream and copper", "#f8f3ec", "#22140c", "#c8693d"),
    ("cleanroom", "Cleanroom", "white and teal", "#f4f8f8", "#072226", "#17a596"),
    ("notebook", "Lab notebook", "paper and blue ink", "#f3ecd9", "#141d33", "#2f5cc0"),
    ("monsoon", "Monsoon", "slate green and rain blue", "#eef1ef", "#13201d", "#468a64"),
    ("scope", "Oscilloscope", "black and trace green", "#050b07", "#0a140e", "#4cf08a"),
    ("goldbond", "Gold bond", "black and bond-wire gold", "#0b0a08", "#15130f", "#e9b949"),
    ("tapeout", "Tape-out night", "magenta and cyan neon", "#12081f", "#7df9ff", "#ff5fc8"),
    ("hotspot", "Hotspot", "an IR-drop heat map", "#0f0a0a", "#ff7a3d", "#d61f3c"),
    ("photonic", "Photonic", "deep blue spectrum", "#060a1c", "#59d4ff", "#ff6fb0"),
    ("contrast", "High contrast", "maximum legibility", "#000000", "#ffffff", "#ffe500")]
THEME_JS = r"""(function(){const T=""" + json.dumps(THEMES) + r""";const de=document.documentElement;
const cur=()=>{try{return localStorage.getItem('atlas.theme')||''}catch(e){return ''}};
const sw=t=>'<i style="--a:'+t[3]+';--b:'+t[4]+';--c:'+t[5]+'"></i>';
const b=document.createElement('button');b.className='thbtn';b.type='button';b.setAttribute('aria-label','Colour theme');b.title='Colour theme';
const paint=()=>{const t=T.find(x=>x[0]===cur())||T[0];b.innerHTML=sw(t);};paint();
const tb=document.querySelector('.topbar');if(tb){const k=tb.querySelector('.ksearch')||tb.querySelector('.btn-gold');tb.insertBefore(b,k);}else{const sl=document.querySelector('.toc .sitelinks');if(sl){b.classList.add('intoc');sl.appendChild(b);}else{b.classList.add('float');document.body.appendChild(b);}}
let pop=null;function close(){if(pop){pop.remove();pop=null;}}
b.onclick=e=>{e.stopPropagation();if(pop)return close();pop=document.createElement('div');pop.className='thpop';pop.setAttribute('role','dialog');
 pop.innerHTML='<h4>Theme</h4><div class="thlist">'+T.map(t=>'<button data-t="'+t[0]+'"'+(t[0]===cur()?' class="on"':'')+'>'+sw(t)+'<span>'+t[1]+'<small>'+t[2]+'</small></span></button>').join('')+'</div>';
 document.body.appendChild(pop);const r=b.getBoundingClientRect();const w=260;let x=Math.min(innerWidth-w-10,Math.max(10,r.right-w));let y=r.bottom+8;if(y+300>innerHeight)y=Math.max(10,r.top-Math.min(560,innerHeight*.8)-8);
 pop.style.left=x+'px';pop.style.top=y+'px';
 pop.onclick=ev=>{ev.stopPropagation();const q=ev.target.closest('button');if(!q)return;const t=q.dataset.t;try{t?localStorage.setItem('atlas.theme',t):localStorage.removeItem('atlas.theme')}catch(x){}
  if(t)de.dataset.theme=t;else delete de.dataset.theme;paint();pop.querySelectorAll('button').forEach(z=>z.classList.toggle('on',z===q));};};
document.addEventListener('click',close);document.addEventListener('keydown',e=>{if(e.key==='Escape')close();});})();"""

def page(title, desc, inner, css, js, fname="index.html"):
    url = SITE + ("" if fname == "index.html" else fname)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<script>var SA_HOME='{SITE}';if(/github\\.io$/.test(location.hostname))location.replace(SA_HOME+location.pathname.replace(/^\\/silicon-atlas\\/?/,'')+location.search+location.hash)</script>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="book"><meta property="og:site_name" content="{BOOK_NAME}">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}assets/social.png">
<meta property="og:image:width" content="1280"><meta property="og:image:height" content="640">
<meta name="twitter:card" content="summary_large_image"><meta name="author" content="{AUTHOR}">
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjggOCAxODQgMTg0Ij48ZGVmcz4KPGxpbmVhckdyYWRpZW50IGlkPSJnb2xkIiB4MT0iMCIgeTE9IjAiIHgyPSIwIiB5Mj0iMSI+PHN0b3Agb2Zmc2V0PSIwIiBzdG9wLWNvbG9yPSIjZmZmMWM5Ii8+PHN0b3Agb2Zmc2V0PSIuNDUiIHN0b3AtY29sb3I9IiNlOWI0NWEiLz48c3RvcCBvZmZzZXQ9Ii41NSIgc3RvcC1jb2xvcj0iI2M5OGEyZSIvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iI2YzY2Y4NiIvPjwvbGluZWFyR3JhZGllbnQ+CjxsaW5lYXJHcmFkaWVudCBpZD0iZ29sZGQiIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBvZmZzZXQ9IjAiIHN0b3AtY29sb3I9IiNmZmU3YTgiLz48c3RvcCBvZmZzZXQ9Ii41IiBzdG9wLWNvbG9yPSIjZDc5YTNjIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjOGE1YTFjIi8+PC9saW5lYXJHcmFkaWVudD4KPHJhZGlhbEdyYWRpZW50IGlkPSJjb3JlIiBjeD0iLjUiIGN5PSIuNDIiIHI9Ii42Ij48c3RvcCBvZmZzZXQ9IjAiIHN0b3AtY29sb3I9IiMyMjM1NWEiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiMwYTEyMjIiLz48L3JhZGlhbEdyYWRpZW50Pgo8cmFkaWFsR3JhZGllbnQgaWQ9Imdsb3ciIGN4PSIuNSIgY3k9Ii41IiByPSIuNSI+PHN0b3Agb2Zmc2V0PSIwIiBzdG9wLWNvbG9yPSIjZTliNDVhIiBzdG9wLW9wYWNpdHk9Ii4zNSIvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iI2U5YjQ1YSIgc3RvcC1vcGFjaXR5PSIwIi8+PC9yYWRpYWxHcmFkaWVudD4KPC9kZWZzPjxwYXRoIGQ9Ik03OCAxODZBODggODggMCAxIDEgMTIyIDE4NloiIGZpbGw9InVybCgjY29yZSkiIHN0cm9rZT0idXJsKCNnb2xkZCkiIHN0cm9rZS13aWR0aD0iNSIvPjxjaXJjbGUgY3g9IjEwMCIgY3k9IjEwMCIgcj0iNzAiIGZpbGw9Im5vbmUiIHN0cm9rZT0idXJsKCNnb2xkZCkiIHN0cm9rZS13aWR0aD0iMS42IiBzdHJva2Utb3BhY2l0eT0iLjciLz48ZyB0cmFuc2Zvcm09InRyYW5zbGF0ZSgxMDAgMTAwKSBzY2FsZSgxLjI0KSB0cmFuc2xhdGUoLTQ4LjQgLTUwKSIgZmlsbD0ibm9uZSIgc3Ryb2tlPSJ1cmwoI2dvbGQpIiBzdHJva2Utd2lkdGg9IjYuNCIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIj48cGF0aCBkPSJNMzguNiAzOUMzNy4yIDM1IDMzLjkgMzIuNSAyOS44IDMyLjVDMjUgMzIuNSAyMS44IDM1LjQgMjEuOCAzOS41QzIxLjggNDQuNiAyNi44IDQ2LjEgMzAuMyA0Ny4zQzM0LjggNDguOCAzOS40IDUwLjggMzkuNCA1N0MzOS40IDYyIDM1LjYgNjcuNSAzMCA2Ny41QzI1LjggNjcuNSAyMi40IDY1LjQgMjAuOCA2MiIvPjxwYXRoIGQ9Ik00NiA2Ny41VjMyLjVMNjAgNjcuNVYzMi41TDY4IDUzTDc2IDMyLjVWNjcuNSIvPjwvZz48L3N2Zz4=">
{FONTS}
<script>try{{var t=localStorage.getItem("atlas.theme");if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<style>
{css}
</style>
</head>
<body>
{inner}
<script>
{js}
</script>
{WIDGET_TAG if WDG_MARK in inner else ''}
<script>{ACTIVITY_JS}</script>
<script src="account.js" defer></script>
<script src="report.js" defer></script>
<script>{THEME_JS}</script>
</body>
</html>
'''

def read_evidence():
    ev = {}
    for f in ("mc_all.txt", "vol1_tests.txt", "kernel_test.txt", "p5_tests.txt", "cosim.txt",
              "fpu_testfloat.txt", "fp_random.txt", "vector_tests.txt", "v_random.txt", "v_random_vm.txt",
              "arch_test.txt", "riscv_dv.txt", "mp_tests.txt", "mp_random.txt", "mp_programs.txt", "soc_tests.txt",
              "soc_cosim.txt", "lint.txt", "soc_openocd.txt", "soc_opensbi.txt", "synth.txt",
              "fpga_sim.txt", "vol0_tests.txt", "vol0_lint.txt", "vol0_spice.txt", "soc_coremark.txt",
              "xbar.txt", "dsp_tests.txt", "dsp_comms.txt", "acc_tests.txt", "analog_tests.txt",
              "serdes_tests.txt", "sec_tests.txt", "pd_tests.txt", "eda_tests.txt", "emb_tests.txt", "emg_tests.txt", "prac_tests.txt", "clkrst_tests.txt", "periph_tests.txt", "formal_tests.txt", "mbist_tests.txt", "power_tests.txt", "soclead_tests.txt", "socgen_tests.txt"):
        p = REPO / "build" / f
        if p.exists():
            for line in p.read_text().splitlines():
                m = re.match(r"(\S+)\s+(\d+) passed\s+(\d+) failed", line)
                if m: ev[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return ev

def read_kv(path):
    """key value lines (the result files the test runners write)."""
    if not path.exists(): return {}
    out = {}
    for line in path.read_text().splitlines():
        k, _, v = line.partition(" ")
        if k and v: out[k] = int(v) if v.isdigit() else v
    return out

def link_paths(body):
    """<code>rtl/soc/soc_sb.sv</code> -> a link to that file (or folder) on GitHub, when it exists in the repository."""
    def f(m):
        path = m.group(1)
        if ("/" not in path and "." not in path) or path.startswith("build/") or not (REPO / path).exists():
            return m.group(0)
        url = (L.GH_TREE if (REPO / path).is_dir() else L.GH_BLOB) + path.rstrip("/")
        return f'<a class="src" href="{url}" target="_blank" rel="noopener" title="Open on GitHub"><code>{path}</code></a>'
    # split so a <code> already inside a link is left alone
    out = re.split(r'(<a\b[^>]*>.*?</a>)', body, flags=re.S)
    return "".join(x if x.startswith("<a") else re.sub(r'<code>([A-Za-z][\w./-]*)</code>', f, x) for x in out)

def main():
    css = (HERE / "style.css").read_text()
    js_vol = (HERE / "js" / "rv.js").read_text() + "\n" + (HERE / "js" / "app.js").read_text()
    where, vols_out, search, stats = {}, [], [], dict(chapters=0, words=0)
    for v in VOLS:
        if not list((HERE / f"vol{v['n']}").glob("*.html")):
            v["empty"] = True; continue
        body, toc, heads, nch = build_volume(v)
        for i in re.findall(r'\bid="([^"]+)"', body):
            if i in where: L.problems.append(f"duplicate id across the site: {i} (vol{where[i]} and vol{v['n']})")
            where[i] = v["n"]
        for t in toc:
            if t[0] == "ch": search.append(dict(t=t[2], v=v["n"], h=f"vol{v['n']}.html#{t[1]}", k="ch", n=t[3]))
        for hid, text, ch in heads:
            search.append(dict(t=text, v=v["n"], h=f"vol{v['n']}.html#{hid}", k="h", c=next((t[2] for t in toc if t[0] == "ch" and t[1] == ch), "")))
        v["toc"], v["nch"] = toc, nch
        stats["chapters"] += nch; stats["words"] += len(re.sub(r"<[^>]+>", " ", body).split())
        vols_out.append((v, body))

    # cross references: href="@id" -> volN.html#id
    def xref(m, vn):
        i = m.group(1)
        if i not in where:
            if DRAFT: print("draft: unresolved cross-reference @" + i); return 'href="index.html#map"'
            L.problems.append("broken cross-reference: @" + i); return m.group(0)
        return f'href="{"" if where[i] == vn else f"vol{where[i]}.html"}#{i}"'
    order = [t[1] for v, _ in vols_out for t in v["toc"] if t[0] == "ch"]
    titles = {t[1]: t[2] for v, _ in vols_out for t in v["toc"] if t[0] == "ch"}
    pos = {c: k for k, c in enumerate(order)}
    for cid, (ids, _) in prereq.PRE.items():
        for i in ids:
            if i not in pos or cid not in pos:
                if not DRAFT: L.problems.append(f"prereq.py: unknown chapter {i if i not in pos else cid}")
            elif pos[i] >= pos[cid]:
                L.problems.append(f"prereq.py: {cid} needs {i}, which comes later in reading order")
    for i, (v, body) in enumerate(vols_out):
        vols_out[i] = (v, re.sub(r"@@T:([\w-]+)@@", lambda m: html.escape(titles.get(m.group(1), m.group(1))), body))
    n_ok, n_run, n_q = L.check_asm()
    for v, body in vols_out:
        body = re.sub(r'href="@([^"]+)"', lambda m: xref(m, v["n"]), body)
        ids = set(re.findall(r'\bid="([^"]+)"', body))
        for href in set(re.findall(r'href="#([^"]+)"', body)):
            if href not in ids: L.problems.append(f"vol{v['n']}: broken internal link #{href}")
        for tag in ("<asm", "<fig ", "<bits ", "<include ", "<chapter", "<part ", "<enc "):
            if tag in body: L.problems.append(f"vol{v['n']}: unprocessed tag left in output: {tag}")
        body = link_paths(body)
        inner = f'<div class="shell">{nav_html(v, v["toc"])}<main>{vol_hero(v)}{body}</main></div>'
        v["html"] = page(f'{BOOK_NAME} · Volume {v["n"]}: {v["title"]}',
                         f'{BOOK_NAME}, Volume {v["n"]}: {v["sub"]}. By {AUTHOR}.', inner, css, js_vol, f"vol{v['n']}.html")

    # catalogue
    ev = read_evidence()
    cat_html, n_topics = catalog.render(BOOK_NAME, TAGLINE, AUTHOR, VOLS, where, ev, stats, search,
                                         dict(asm=n_ok, run=n_run, qemu=n_q), L.problems)
    # the platform pages: guide, tracks, lab, interviews, playground
    ev["lab"] = read_kv(REPO / "build" / "lab_validation.txt")
    plat_ctx = dict(page=page, css=css, vols=VOLS, repo=REPO, ev=ev, stats=dict(stats, vols=sum(1 for v in VOLS if not v.get("empty"))))
    plat_pages, plat_problems = plat.build(plat_ctx)
    L.problems += plat_problems
    cat_html = re.sub(r'<div class="topbar">.*?</div>', lambda m: plat.topbar("index.html"), cat_html, count=1, flags=re.S)
    cat_html = cat_html.replace('<section class="band" id="paths">', plat.platform_band(stats) + '<section class="band" id="paths">', 1)
    n_lab = len(plat.lab.all_exports())
    cat_html, nh = re.subn(r'<aside class="hcard hud">.*?</aside>', lambda m: plat.diemap([("lessons", plat_ctx["n_lessons"]), ("problems", n_lab),
        ("interview questions", len(plat.interviews_data.T))], VOLS), cat_html, count=1, flags=re.S)
    if not nh: L.problems.append("home: hero card not found for the chip")
    if L.problems:
        print("\n\n".join(L.problems)); print(f"\n{len(L.problems)} problem(s)"); sys.exit(1)
    for fn, h in plat_pages.items():
        (REPO / fn).write_text(h)
    (REPO / "search.json").write_text(plat_ctx["search_json"])
    (REPO / "lessonmap.json").write_text(json.dumps(plat_ctx["lessonmap"], separators=(",", ":")))
    (REPO / "server" / "routes_data.js").write_text("// Generated by book/build.py from the routes in book/sitepages.py: lessons and problems per route.\n"
        "export const ROUTES = " + json.dumps(plat_ctx["routes"], separators=(",", ":")) + ";\n")
    (REPO / "widgets.js").write_text((REPO / "book" / "widgets.js").read_text())
    (REPO / "account.js").write_text((REPO / "book" / "js" / "account.js").read_text())
    (REPO / "report.js").write_text((REPO / "book" / "js" / "report.js").read_text())
    for v, _ in vols_out:
        (REPO / f"vol{v['n']}.html").write_text(v["html"])
    (REPO / "index.html").write_text(page(f"{BOOK_NAME}: {TAGLINE}", f"{TAGLINE}. By {AUTHOR}.", cat_html, css,
                                          (HERE / "js" / "catalog.js").read_text()))
    import datetime
    today = datetime.date.today().isoformat()
    urls = [SITE] + [f"{SITE}{fn}" for fn in plat_pages if fn not in ("admin.html", "welcome.html", "cert.html", "board.html")] + [f"{SITE}vol{v['n']}.html" for v, _ in vols_out]
    (REPO / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    (REPO / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /api/\nSitemap: {SITE}sitemap.xml\n")
    print(f"built index.html + {len(vols_out)} volume(s): {stats['chapters']} chapters, ~{stats['words']} words, "
          f"{n_topics} catalogue topics, {n_ok} assembly blocks assembled, {n_run} run in rv.js, {n_q} run on QEMU")

if __name__ == "__main__":
    main()
