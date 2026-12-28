"""catalog.py : the topic map shown on index.html.

Each topic: (key, name, full name, category, depth, target id, evidence suites, one line).
  depth   built  = implemented in this repository's RTL and passing the official tests
          run    = taught, and every example is executed (QEMU or the in-page simulator)
          taught = explained in full, with encodings and worked examples
          map    = summarised so you know what it is and where to read more
  target  a chapter or section id anywhere in the book; the build fails if it does not exist
  evidence  result lines from the test runners ("rv32um" -> 8 passed 0 failed)
"""
import html, prereq, pathlib
HERE = pathlib.Path(__file__).resolve().parent

CATS = [
    ("fund", "Fundamentals: devices to RTL"), ("base", "Base ISA"), ("ana", "Analog, mixed-signal, clocks"), ("io", "High-speed interfaces"), ("sec", "Power, security, safety"), ("pd", "Physical design and test"), ("eda", "EDA algorithms"), ("sw", "Embedded software"), ("emg", "Emerging hardware"), ("prac", "Practice and review"), ("dsp", "DSP and communications"), ("accel", "Accelerators"), ("int", "Integer extensions"), ("fp", "Floating point"), ("vec", "Vector"),
    ("sec", "Security"), ("priv", "Privileged architecture"), ("sys", "Platform and system"),
    ("uarch", "Microarchitecture"), ("impl", "Implementation and verification"), ("multicore", "Multi-core"), ("soc", "System-on-chip"),
]
DEPTH = {"built": "Built and tested", "run": "Taught and executed", "taught": "Taught in full", "map": "Mapped"}

T = [
    # ---- fundamentals (Volume 0) ----
    ("elec", "Electricity", "R, C, RC delay, CV² energy, wires", "fund", "taught", "charge", [], "The six quantities and three equations behind every speed and power number."),
    ("mosfet", "MOSFET", "Doping, channel, regions, leakage, FinFET, GAA", "fund", "run", "mosfet", ["vol0-spice"], "Measured I-V curves; why nMOS passes 0 and pMOS passes 1; the end of Dennard scaling."),
    ("cmosinv", "CMOS inverter", "Transfer curve, noise margins, FO4, power", "fund", "run", "cmosinv", ["vol0-spice"], "Measured VTC, delay, energy, ring oscillator and supply-voltage scaling."),
    ("cmosgates", "CMOS gates", "NAND, NOR, AOI, logical effort, cell libraries", "fund", "run", "cmosgates", ["vol0-spice"], "Series/parallel networks, why NAND beats NOR (measured), sizing a path."),
    ("fab", "Fabrication", "Lithography, FEOL/BEOL, PDK, yield, packaging", "fund", "taught", "fab", [], "How a wafer becomes chips, what a PDK holds, chiplets and yield."),
    ("boolean", "Boolean logic", "Laws, SOP/POS, K-maps, hazards", "fund", "taught", "boolean", [], "Minimisation by hand and what synthesis tools do instead."),
    ("combo", "Combinational blocks", "Mux, decoder, priority encoder, shifter", "fund", "built", "combo", ["vol0-rtl"], "Tested priority encoder and barrel shifter; binary, one-hot, Gray."),
    ("adders", "Adders, multipliers", "Ripple, lookahead, Kogge-Stone, Booth", "fund", "built", "arith", ["vol0-rtl"], "Three adders and a Booth multiplier, tested, with measured gates and depth."),
    ("seqlogic", "Latches and flip-flops", "Setup, hold, metastability, resets, LFSR", "fund", "built", "seq", ["vol0-rtl"], "Master-slave flop timing, MTBF, reset styles, a maximal-length LFSR."),
    ("sta", "Static timing", "Setup/hold, skew, corners, OCV, SDC", "fund", "taught", "timing", [], "The two inequalities, worked examples, and the SDC every designer writes."),
    ("fsmv0", "State machines", "Moore, Mealy, encoding, valid/ready", "fund", "built", "fsm", ["vol0-rtl"], "A tested sequence detector and the handshake rules buses use."),
    ("memv0", "Memories and ECC", "SRAM 6T, DRAM, flash, SECDED", "fund", "built", "memories", ["vol0-rtl"], "How each memory works; Hamming SECDED tested on every 1- and 2-bit error."),
    ("cdc", "FIFOs and CDC", "Sync/async FIFO, arbiters, synchronizers", "fund", "built", "fifocdc", ["vol0-rtl"], "An async FIFO tested across two unrelated clocks; the CDC rules."),
    ("svsynth", "SystemVerilog for synthesis", "Rules, latches, mismatches, lint", "fund", "built", "hdl", ["vol0-lint"], "Every Volume 0 module Verilator -Wall clean, with reasoned waivers."),
    ("dvbasic", "Verification basics", "Testbenches, models, assertions, coverage", "fund", "built", "dvbasics", ["vol0-rtl"], "Self-checking tests with reference models; the industrial toolbox."),
    ("chipflow", "Chip flow", "Spec to silicon, sign-off checks, FPGA vs ASIC", "fund", "taught", "chipflow", [], "Every step with its inputs, outputs, proofs and tools."),
    ("atlas8", "Atlas-8 computer", "A stored-program machine from the parts", "fund", "built", "computer", ["vol0-rtl"], "Runs two programs; the bridge to the RISC-V cores of Volume 1."),
    # ---- DSP and communications (Volume 7) ----
    ("samp", "Sampling, ADC SQNR", "Nyquist, aliasing, 6.02N + 1.76, ENOB", "dsp", "run", "sampling", ["dsp-comms"], "SQNR against bits measured to within 0.1 dB of theory."),
    ("dftfft", "DFT and FFT", "Butterflies, windows, architectures", "dsp", "taught", "dft", [], "From N² to N log N, and SDF, MDC and memory-based FFTs compared."),
    ("fftrtl", "FFT in RTL", "64-point R2SDF streaming pipeline", "dsp", "built", "fftrtl", ["dsp-rtl"], "Tested against numpy on 40 frames; SQNR measured and explained."),
    ("fir", "FIR, IIR, CIC, CORDIC", "Fixed point, filters, NCO", "dsp", "built", "fixedpt", ["dsp-rtl"], "Bit-exact FIR; CORDIC within 1.7 LSB over every phase."),
    ("qam", "Modulation", "BPSK to 4096-QAM, EVM, RRC", "dsp", "run", "modulation", ["dsp-comms"], "BER curves measured against theory for four modulations."),
    ("fec", "CRC and FEC", "CRC-32, Viterbi, LDPC, polar", "dsp", "built", "chcoding", ["dsp-rtl"], "CRC-32 RTL matches zlib; measured coding gain of soft Viterbi."),
    ("ofdm", "OFDM", "Cyclic prefix, equalisation, PAPR", "dsp", "run", "ofdm", ["dsp-comms"], "With and without cyclic prefix over multipath, measured."),
    ("nr", "5G NR, MIMO", "Numerology, massive MIMO, beamforming", "dsp", "run", "wireless", ["dsp-comms"], "The 5G PHY parameters and a steered array pattern."),
    ("radar", "Radar and SDR", "FMCW range/Doppler/angle, SDR chains", "dsp", "run", "radar", ["dsp-comms"], "FMCW range FFT detects two targets to within 0.05 m."),
    # ---- analog (Volume 9) ----
    ("ssm", "Transistor as amplifier", "gm, ro, intrinsic gain, mirrors, noise, matching", "ana", "run", "analogwhy", ["analog"], "A current mirror measured; kT/C and Pelgrom limits."),
    ("ota", "Op-amps", "5T OTA, Miller two-stage, comparators", "ana", "run", "opamp", ["analog"], "Gain, bandwidth and phase margin measured in ngspice."),
    ("bgldo", "Bandgap and LDO", "PTAT + CTAT, trim, load steps, DC-DC", "ana", "run", "refs", ["analog"], "22.7 ppm/°C bandgap and an LDO load step, measured."),
    ("adcdac", "ADCs and DACs", "Flash, SAR, pipeline, sigma-delta, FOMs", "ana", "run", "adc", ["analog"], "SAR mismatch DNL/INL and sigma-delta SNR simulated."),
    ("pll", "Clocks and PLLs", "Oscillators, charge-pump PLL, jitter, CDR", "ana", "run", "clocks", ["analog"], "A PLL locking to 1 GHz, behavioural model."),
    ("ioesd", "I/O and ESD", "Pads, clamps, latch-up, AMS verification", "ana", "taught", "iodesd", [], "The chip's edge and how mixed-signal designs are verified."),
    # ---- interfaces (Volume 10) ----
    ("serdes", "SerDes lanes", "TX/RX blocks, NRZ vs PAM4, link budget", "io", "run", "serdesintro", ["serdes"], "Every block of a lane and the numbers that size it."),
    ("eq", "Equalisation", "Pulse response, FFE, CTLE, DFE, eyes", "io", "run", "equalise", ["serdes"], "A closed 56 Gb/s eye opened by FFE and DFE, NRZ and PAM4."),
    ("8b10b", "Line coding and BIST", "8b/10b, 64b/66b, 128b/130b, PRBS", "io", "built", "pcs", ["serdes"], "8b/10b RTL tested exhaustively; PRBS31 checker counts injected errors."),
    ("pcie", "PCIe, CXL, UCIe", "Layers, LTSSM, credits, coherence", "io", "taught", "pcie", [], "Generations, layers and the CXL protocols."),
    ("ddr", "DRAM PHYs", "DDR4/5, LPDDR5, HBM, DFI, training", "io", "taught", "ddrphy", [], "The controller/PHY split and boot-time training."),
    ("buses", "Everyday interfaces", "USB, Ethernet, MIPI, I2C/I3C, SPI, CAN", "io", "taught", "periphbus", [], "Rates, wires and layers in one table."),
    # ---- power, security, safety (Volume 11) ----
    ("lp", "Low-power techniques", "Clock/power gating, multi-Vt, DVFS", "sec", "run", "lowpower", ["sec"], "Every technique by the term it attacks; DVFS and break-even measured."),
    ("upf", "UPF power intent", "Domains, switches, isolation, retention", "sec", "built", "upf", ["sec"], "UPF for this SoC, checked against the RTL; sequencer tested."),
    ("rot", "Root of trust, secure boot", "OTP, TRNG, keys, SHA-256", "sec", "built", "hwsec", ["sec"], "SHA-256 RTL equals hashlib on 259 messages."),
    ("sca", "Side channels and faults", "CPA, masking, glitches", "sec", "run", "sidechan", ["sec"], "Full AES key recovered by CPA; masking defeats it."),
    ("fusa", "Functional safety", "ISO 26262, lock-step, SECDED", "sec", "built", "safety", ["sec"], "2,000 injected faults; SECDED exhaustive per word."),
    ("rel", "Aging and wear-out", "EM, BTI, HCI, TDDB", "sec", "taught", "aging", [], "Mechanisms and the design response to each."),
    # ---- physical design (Volume 12) ----
    ("pdk", "PDK and cell libraries", "Liberty, LEF, GDS, decks; SKY130", "pd", "built", "pdkintro", ["pd"], "A Liberty reader on the real SKY130 HD library."),
    ("asicsyn", "Synthesis to cells", "Yosys + ABC on SKY130, SDC", "pd", "run", "synthasic", ["pd"], "13 blocks from the book synthesised and timed."),
    ("pnr", "Place and route", "Floorplan, PDN, placement, CTS, routing", "pd", "taught", "pnr", [], "Each step, its figure of merit and its failure modes."),
    ("pdso", "Physical sign-off", "MCMM STA, IR/EM, DRC, LVS, LEC", "pd", "taught", "pdsignoff", [], "Every check before tape-out, open and commercial tools."),
    ("dftatpg", "Scan and ATPG", "Scan insertion, stuck-at, coverage", "pd", "built", "scanatpg", ["pd"], "Scan chain inserted and tested; 99.9 % test coverage."),
    ("tt", "Tiny Tapeout project", "Harness, info.yaml, gate-level test", "pd", "built", "tapeout", ["pd"], "Atlas-8 ready to submit: RTL and gate-level tests pass."),
    ("postsi", "Post-silicon", "Sort, package, bin, bring-up", "pd", "taught", "postsi", [], "What happens after the wafers return."),
    # ---- EDA algorithms (Volume 13) ----
    ("edamap", "EDA problem map", "Problems, complexity, algorithms", "eda", "taught", "edaintro", [], "Every tool's core problem and algorithm family."),
    ("qm", "Logic minimisation", "Quine-McCluskey, AIGs, ABC", "eda", "built", "logicmin", ["eda"], "Exact two-level minimiser checked on 300 functions."),
    ("bdd", "BDDs and equivalence", "ROBDD, ITE, variable order, SAT", "eda", "built", "formal", ["eda"], "Two adder netlists proved equal; a mutant caught."),
    ("sta", "Static timing analysis", "Timing graph, NLDM, slack", "eda", "built", "statiming", ["pd", "eda"], "The timer behind Volume 12, line by line."),
    ("plrt", "Placement and routing", "Quadratic, annealing, A*, PathFinder", "eda", "built", "placeroute", ["eda"], "A real netlist placed and routed with zero overflow."),
    # ---- embedded software (Volume 14) ----
    ("bare", "Bare-metal software", "crt0, linker script, drivers, PLIC", "sw", "built", "baremetal", [], "Reset vector to main, and interrupt-driven drivers."),
    ("rtos", "Preemptive RTOS", "Context switch, scheduler, mutexes", "sw", "built", "rtos", ["emb"], "An RTOS tested on the RTL SoC; priority inheritance measured."),
    ("boot", "Boot chain, device tree", "ROM, OpenSBI, U-Boot, DTS", "sw", "run", "bootchain", ["emb"], "OpenSBI boots the SoC; the device tree compiles."),
    ("linux", "Road to Linux", "Requirements and bring-up plan", "sw", "taught", "linuxpath", [], "What the kernel needs and what this SoC has."),
    # ---- emerging hardware (Volume 15) ----
    ("gaa", "After FinFET", "GAA, backside power, CFET, 3D", "emg", "taught", "moreMoore", [], "The structural levers of scaling and integration."),
    ("aimc", "Analog in-memory computing", "Crossbars, variation, ADCs", "emg", "run", "aimc", ["emg"], "A real network on simulated crossbars."),
    ("photon", "Photonic meshes", "MZI, unitary decomposition", "emg", "run", "photonic", ["emg"], "Any unitary programmed into MZIs; fidelity against phase error."),
    ("qctl", "Qubit control", "Transmon, Rabi, DRAG, control chain", "emg", "run", "qubitctl", ["emg"], "Leakage cut 75x by DRAG pulses."),
    ("snn", "Neuromorphic", "LIF neurons, event sensors", "emg", "run", "neuromorphic", ["emg"], "Spiking neuron simulated against its closed form."),
    # ---- practice (Volume 16) ----
    ("proc", "Engineering practice", "Phases, sign-offs, ECOs, spins", "prac", "taught", "practice", [], "How a chip project runs, phase by phase."),
    ("econ", "Chip economics", "Dies per wafer, yield, chiplets", "prac", "run", "economics", ["prac"], "Cost per good die by node; chiplets vs monolithic."),
    ("cases", "Case-study SoCs", "Phone, car, meter, data centre", "prac", "taught", "casestudies", [], "Four real systems read volume by volume."),
    ("cheat", "Cheat sheet", "One row per volume", "prac", "taught", "cheatsheet", [], "What to remember from each volume."),
    ("gloss", "Glossary", "Acronyms and terms", "prac", "taught", "glossary", [], "Every acronym of the book."),
    ("quiz", "Quiz bank", "All Check-yourself questions", "prac", "built", "quizbank", ["prac"], "Generated from every chapter at build time."),
    # ---- integration and sign-off (Volumes 4, 6, 11, 12, 16) ----
    ("clkrst", "Clocks, resets, CDC", "ICG, glitch-free mux, reset sequencer, APB bridge", "soc", "built", "clkrst", ["clkrst"], "Clock/reset unit tested in real time; every crossing classified."),
    ("soclead", "SoC lead's checks", "SDC, QoS model, budgets, IRQ latency", "soc", "run", "soclead", ["soclead"], "Constraints linted, DRAM QoS modelled, latency measured on RTL."),
    ("periph2", "Peripheral subsystem v2", "Timer/PWM, I2C, RTC domain, pin mux", "soc", "built", "periph2", ["periph"], "Built like production IP, with a powered-off RTC domain."),
    ("regmap", "Generated register maps", "One source: RTL, C, docs, RAL", "soc", "built", "regmap", ["periph"], "Four views of 28 registers that cannot disagree."),
    ("socgen", "SoC generator", "One YAML: RTL top, decode, headers, boot ROM, DT, IP-XACT, datasheet", "soc", "built", "socgen", ["socgen"], "Three SoCs generated, booted and costed from three files; decode proved for all addresses."),
    ("uvm", "Class-based verification", "Driver, monitor, RAL, scoreboard, coverage", "impl", "built", "uvmenv", ["periph"], "100 % functional coverage; found a real status race."),
    ("fv", "Formal property checking", "BMC, k-induction, mutants, equivalence", "impl", "built", "formalfv", ["formal"], "Three blocks fully proved; every proof backed by a mutant."),
    ("vplan", "Verification plan, sign-off", "Features, evidence, criteria", "impl", "taught", "vplan", [], "The plan for the peripheral subsystem, filled in."),
    ("pwrso", "Power sign-off", "Activity-based power, power-aware simulation", "sec", "run", "pwrsignoff", ["power"], "Clock gating measured on SKY130 from gate-level activity."),
    ("mbist", "Memory BIST", "March C-, MATS+, fault injection", "pd", "built", "mbistch", ["mbist"], "1,400 injected faults: March C- catches all."),
    ("eco", "Engineering change orders", "Spare cells, metal-only, equivalence", "pd", "built", "ecoch", ["soclead"], "A spare-cell patch proved equivalent."),
    ("specs", "Spec templates", "Architecture and micro-architecture", "prac", "taught", "specs", [], "Both documents filled for the timer."),
    ("bringup", "Bring-up checklist", "Power to OS, in order", "prac", "taught", "bringup", [], "Eleven steps with pass criteria and suspects."),
    ("errata", "Errata", "Template and example", "prac", "taught", "errata", [], "A real pre-silicon bug written up as an erratum."),
    ("sched", "Schedule, staffing, IP", "Phases, team, vendor checklist", "prac", "taught", "schedule", [], "How long and how many, and what to ask IP vendors."),
    ("intvw", "Interview bank", "Questions by role", "prac", "taught", "interview", [], "Questions for each role, mapped to chapters."),
    # ---- accelerators (Volume 8) ----
    ("accwhy", "Why accelerators", "Energy per operation, dark silicon", "accel", "taught", "accwhy", [], "Where the energy goes and why specialisation wins."),
    ("roof", "Roofline", "Compute- vs memory-bound, DRAM types", "accel", "run", "roofline", ["acc-rtl"], "Rooflines for three machines and the systolic tiles."),
    ("gpu", "GPUs", "SIMT, warps, coalescing, tensor cores", "accel", "taught", "gpu", [], "The programming model mapped onto an SM."),
    ("sysarr", "Systolic arrays, NPUs", "TPU-style INT8 matrix engine", "accel", "built", "systolic", ["acc-rtl"], "8x8 INT8 array, 200 tiles bit-exact against numpy."),
    ("quant", "Quantisation", "INT8/INT4, BF16, FP8, MX formats", "accel", "run", "quant", ["acc-rtl"], "Accuracy against bits measured on a small network."),
    ("xfmr", "Transformers in hardware", "Prefill vs decode, KV cache, FlashAttention", "accel", "taught", "xfmr", [], "Why LLM decode is memory-bound, with the arithmetic."),
    ("fpgaarch", "FPGA architecture", "LUTs, DSP, BRAM, routing, open flows", "accel", "taught", "fpgaarch", [], "The fabric and RTL that maps to it."),
    ("hls", "CGRAs and HLS", "Pipelining, II, unrolling, tools", "accel", "taught", "cgrahls", [], "From C++ loops to hardware."),
    # ---- base ----
    ("rv32i", "RV32I", "Base integer ISA, 40 instructions", "base", "built", "instructions", ["rv32ui"], "Every instruction, its encoding and its semantics; three cores implement it."),
    ("formats", "Formats", "R I S B U J encodings", "base", "built", "formats", [], "Why the immediate bits are scrambled, and how to encode by hand."),
    ("abi", "ABI", "Calling convention ILP32 / LP64", "base", "run", "functions", [], "Registers, stack frames, leaf and recursive functions."),
    ("toolchain", "Toolchain", "Compiler, assembler, linker, loader", "base", "run", "toolchain", [], "Relocations, linker scripts, crt0, ELF to memory image."),
    ("rv64i", "RV64I", "64-bit base and the W instructions", "base", "run", "rv64", [], "What changes at 64 bits, and why the W forms exist."),
    ("rv32e", "RV32E", "Embedded base with 16 registers", "base", "taught", "rv64--rv32e-and-rv64e-16-registers", [], "The reduced register file and its ILP32E ABI."),
    ("profiles", "Profiles", "RVA23, RVB23 and ISA naming", "base", "taught", "landscape", [], "How extensions are named, grouped and ratified."),
    # ---- integer extensions ----
    ("m", "M", "Integer multiply and divide", "int", "built", "mext", ["rv32um"], "Eight instructions, the division corner cases, an iterative divider."),
    ("a", "A", "Atomics: LR/SC and AMOs", "int", "built", "aext", ["rv32ua"], "Reservations, AMOs, aq/rl, locks and lock-free code."),
    ("ztso", "Ztso", "Total store ordering", "int", "taught", "rvwmo--ztso-the-x86-model-as-an-option", [], "The x86 memory model as an option."),
    ("rvwmo", "RVWMO", "The memory consistency model", "int", "taught", "rvwmo", [], "Preserved program order, fences, litmus tests, C11 mappings."),
    ("c", "C / Zca", "Compressed 16-bit instructions", "int", "built", "cext", ["rv32uc"], "The nine compressed formats and a complete decompressor."),
    ("zcb", "Zcb Zcmp Zcmt", "More code-size extensions", "int", "taught", "cext--beyond-c-zcb-zcmp-zcmt-and-zcmop", [], "Byte/half loads, push/pop, table jumps."),
    ("zba", "Zba", "Address generation (shNadd)", "int", "built", "bext", ["rv32uzba"], "Index scaling in one instruction."),
    ("zbb", "Zbb", "Basic bit manipulation", "int", "built", "bext", ["rv32uzbb"], "clz, ctz, cpop, min/max, rotates, rev8, orc.b."),
    ("zbc", "Zbc", "Carry-less multiply", "int", "built", "bext", ["rv32uzbc"], "clmul for CRCs and GF(2) arithmetic."),
    ("zbs", "Zbs", "Single-bit instructions", "int", "built", "bext", ["rv32uzbs"], "Set, clear, invert and extract one bit."),
    ("zicond", "Zicond", "Conditional zero", "int", "built", "smallext", ["rv32uzicond"], "Branch-free selects with czero.eqz / czero.nez."),
    ("zifencei", "Zifencei", "Instruction-fetch fence", "int", "built", "smallext--zifencei-self-modifying-code", [], "Self-modifying code and JITs."),
    ("zicntr", "Zicntr Zihpm", "Counters and performance monitors", "int", "built", "smallext--zicntr-and-zihpm-counters", ["rv32mi"], "cycle, time, instret and the hpm counters."),
    ("cmo", "Zicbom Zicboz Zicbop", "Cache-management operations", "int", "taught", "smallext--zicbom-zicboz-zicbop-cache-block-operations", [], "Clean, flush, zero and prefetch cache blocks."),
    ("hints", "Hints", "Zihintpause, Zihintntl, Zimop, Zawrs", "int", "taught", "smallext--hints-and-may-be-operations", [], "Instructions that may do nothing, on purpose."),
    ("zilsd", "Zilsd Zclsd", "RV32 load/store pair", "int", "map", "v2-index", [], "64-bit loads and stores on register pairs."),
    ("amocas", "Zacas Zabha", "Compare-and-swap, byte/half AMOs", "int", "taught", "aext--zacas-zabha-zalasr-and-zawrs", [], "The 2023-24 additions to atomics."),
    # ---- floating point ----
    ("ieee", "IEEE 754", "Floating-point formats and rounding", "fp", "built", "ieee754", ["testfloat"], "Sign, exponent, fraction; NaN, infinity, subnormals; five rounding modes."),
    ("f", "F", "Single-precision floating point", "fp", "built", "fext", ["rv32uf", "v-rv32uf", "fp-random"], "32 f registers, fcsr, FMA, conversions, NaN-boxing."),
    ("d", "D", "Double-precision floating point", "fp", "built", "fext--d-double-precision", ["rv32ud", "v-rv32ud"], "64-bit registers and the ILP32D / LP64D ABIs."),
    ("fpu", "FPU design", "Building an FPU", "fp", "built", "fpurtl", ["testfloat", "fp-random"], "One FMA datapath, an iterative divider, one rounder; verified with TestFloat and Spike."),
    ("q", "Q", "Quad-precision floating point", "fp", "map", "fpmore--q-quad-precision", [], "128-bit floating point for RV64."),
    ("zfh", "Zfh Zfhmin", "Half precision", "fp", "run", "fpmore", [], "16-bit floats for ML and graphics."),
    ("zfa", "Zfa", "Additional FP instructions", "fp", "run", "fpmore--zfa-the-missing-pieces", [], "fli, fminm/fmaxm, fround, fleq/fltq."),
    ("zfinx", "Zfinx Zdinx", "Floating point in integer registers", "fp", "taught", "fpmore--zfinx-zdinx-zhinx-no-f-registers", [], "FP without a separate register file."),
    ("bf16", "Zfbfmin", "BFloat16 conversions", "fp", "taught", "fpmore--bfloat16-zfbfmin-zvfbfmin-zvfbfwma", [], "BF16 scalar and vector support."),
    # ---- vector ----
    ("v", "V", "The vector extension 1.0", "vec", "run", "vext", [], "VLEN, SEW, LMUL, vsetvli, masks, tail policy."),
    ("vprog", "Vector code", "Strip-mining by example", "vec", "run", "vprog", [], "memcpy, saxpy, strlen, reductions, matrix multiply, run at three VLENs."),
    ("zve", "Zve*", "Embedded vector subsets", "vec", "built", "vext--embedded-subsets-zve", ["vector-tests"], "Vector for microcontrollers; Zve32f with VLEN = 128 is built."),
    ("vecunit", "Vector unit", "Building a vector unit", "vec", "built", "vecrtl", ["vector-tests", "v-random", "v-random-vm"], "Every Zve32f instruction, element-serial, with paging and precise vstart."),
    ("zvfh", "Zvfh Zvbb", "Vector half precision and bit manipulation", "vec", "taught", "vprog--more-vector-extensions", [], "Zvfh, Zvbb, Zvbc, Zvkb and friends."),
    # ---- security ----
    ("zk", "Zk*", "Scalar cryptography", "sec", "run", "crypto", [], "AES, SHA-2, SM3/SM4, entropy source."),
    ("zvk", "Zvk*", "Vector cryptography", "sec", "taught", "crypto--vector-cryptography", [], "AES and SHA on vector registers."),
    ("cfi", "Zicfiss Zicfilp", "Control-flow integrity", "sec", "taught", "cfi", [], "Shadow stacks and landing pads against ROP/JOP."),
    ("pmp", "PMP", "Physical memory protection", "sec", "built", "pmp", ["rv32mi"], "TOR, NA4, NAPOT, locking; checked on every access."),
    ("pma", "PMA IOPMP SPMP", "Physical memory attributes and newer protection", "sec", "taught", "pmp--pma-iopmp-and-spmp", [], "Fixed platform properties; DMA and S-mode protection."),
    ("pm", "Pointer masking", "Smmpm, Smnpm, Ssnpm, Supm", "sec", "map", "privmore", [], "Tags in the top bits of pointers."),
    ("smepmp", "Smepmp", "PMP enhancements (ePMP)", "sec", "taught", "pmp--smepmp-locking-m-mode-out", [], "Machine-mode lockdown rules."),
    # ---- privileged ----
    ("modes", "M S U", "Privilege modes and execution environments", "priv", "built", "privmodes", ["rv32si"], "Who runs where, and the SBI/ABI interfaces between them."),
    ("csrs", "CSRs", "The complete CSR map", "priv", "built", "csrmap", ["rv32mi"], "Every standard CSR, its fields and WARL rules."),
    ("mtrap", "M traps", "Machine-mode traps and interrupts", "priv", "built", "traps", ["rv32mi"], "mtvec, mepc, mcause, mret, the timer."),
    ("deleg", "Delegation", "S-mode traps, medeleg/mideleg, sret", "priv", "built", "strap", ["rv32si"], "How an OS gets its own traps."),
    ("sv32", "Sv32", "Two-level page tables", "priv", "built", "vm", ["v-rv32ui", "v-rv32um", "v-rv32ua", "v-rv32uc"], "Page walk in hardware, demand paging tested."),
    ("sv39", "Sv39 Sv48 Sv57", "64-bit virtual memory", "priv", "taught", "vm--sv39-sv48-and-sv57", [], "Three to five levels; the same algorithm."),
    ("svext", "Svnapot Svpbmt Svinval Svadu", "Virtual-memory extensions", "priv", "taught", "vm--the-sv-extensions", [], "Contiguous pages, memory types, finer fences, hardware A/D."),
    ("h", "H", "The hypervisor extension", "priv", "taught", "hyp", [], "VS/VU modes, two-stage translation, guest traps."),
    ("smstateen", "Sm* / Ss*", "Other privileged extensions", "priv", "taught", "privmore", [], "Sstc, Sscofpmf, Smstateen, Smrnmi, Smcsrind, Svvptc."),
    # ---- platform / system ----
    ("clint", "CLINT / ACLINT", "Timer and software interrupts", "sys", "built", "interrupts", [], "mtime, mtimecmp, msip and the Sstc alternative."),
    ("sstc", "Sstc", "Supervisor timer compare", "sys", "taught", "interrupts--sstc-a-timer-for-s-mode", [], "stimecmp: a kernel timer without firmware."),
    ("plic", "PLIC", "Platform-level interrupt controller", "sys", "taught", "interrupts--device-interrupts-the-plic", [], "Priorities, thresholds, claim and complete."),
    ("aia", "AIA", "Advanced interrupt architecture", "sys", "taught", "interrupts--aia-the-advanced-interrupt-architecture", [], "IMSIC, APLIC, message-signalled interrupts."),
    ("sbi", "SBI", "Supervisor binary interface, OpenSBI", "sys", "run", "boot", [], "Boot flow, SBI calls, HSM, timer, IPI, console."),
    ("kernel", "Mini kernel", "M + S + U on the RTL and on QEMU", "sys", "built", "minikernel", ["kernel"], "One binary: firmware, kernel, process, page tables, syscalls."),
    ("debug", "Debug", "External debug, triggers, JTAG", "sys", "taught", "debug", [], "Debug module, abstract commands, Sdtrig, OpenOCD/GDB."),
    ("trace", "Trace", "Processor trace (E-trace, N-trace)", "sys", "map", "debug--processor-trace", [], "Branch-trace encoders and why they exist."),
    # ---- microarchitecture ----
    ("singlecycle", "Single-cycle", "One instruction per clock", "uarch", "built", "single-cycle", ["single-cycle"], "The simplest correct datapath."),
    ("multicycle", "Multi-cycle", "One shared memory port, a state machine", "uarch", "built", "multicycle", ["rv32ui"], "The reference core: RV32IMAFDC, Zve32f and privilege."),
    ("pipe5", "5-stage pipeline", "Forwarding, stalls, flushes", "uarch", "built", "pipeline", ["pipeline"], "The classic in-order pipeline."),
    ("pipevar", "Pipeline variants", "2-, 3- and deep pipelines, precise traps", "uarch", "built", "pipevariants", ["p5-bp0"], "Where the stage boundaries go, and traps in a pipeline."),
    ("bpred", "Branch prediction", "Static, bimodal, gshare, BTB, RAS", "uarch", "built", "bpred", ["p5-bp1", "p5-bp2", "p5-bp3"], "Predictors in RTL, measured on real programs."),
    ("caches", "Caches", "Direct-mapped and set-associative", "uarch", "built", "caches", [], "Tags, lines, write policies, measured hit rates."),
    ("tlb", "TLB", "Translation caching", "uarch", "built", "caches--the-tlb", [], "A TLB in front of the page walker."),
    ("superscalar", "Superscalar", "Dual issue in order", "uarch", "run", "superscalar", [], "Issue rules, register-file ports, measured IPC."),
    ("ooo", "Out-of-order", "Renaming, ROB, issue queues, LSQ", "uarch", "run", "ooo", [], "Tomasulo to a modern core, with a cycle-level model."),
    ("vuarch", "Vector hardware", "Lanes, chaining, renaming vectors", "uarch", "taught", "ooo--vector-units", [], "How vector instructions become hardware."),
    ("realcores", "Real cores", "Ibex, CVA6, BOOM, XiangShan, C910...", "uarch", "map", "realcores", [], "What shipping designs chose and why."),
    # ---- implementation and verification ----
    ("riscvtests", "riscv-tests", "Official ISA tests", "impl", "built", "verification", ["single-cycle", "pipeline"], "How to run them and what each suite covers."),
    ("act", "riscv-arch-test", "Compliance tests against the Sail golden model", "impl", "built", "archtest", ["arch-test"], "424 applicable tests, every signature identical to Sail's; ACT4 configuration included."),
    ("riscvdv", "riscv-dv", "Random instruction generator", "impl", "built", "riscvdv", ["riscv-dv"], "Every generated program identical to Spike in lock-step; pygen's own defects documented per test."),
    ("vtools", "Verification toolbox", "Every open tool, fresher to sign-off", "impl", "taught", "vtools", [], "riscv-formal, FORCE-RISCV, ISAC, core-v-verif, ImperasDV: what each proves."),
    ("frontier", "RISC-V today", "RVA23, RVB23, matrix, CHERI", "impl", "taught", "frontier", [], "The ratified baseline and what is being standardised next."),
    ("cosim", "Co-simulation", "Lock-step against Spike", "impl", "built", "verify2--co-simulation-with-spike", ["cosim"], "Trace comparison, RVFI, and finding the first divergence."),
    ("formal", "Formal", "riscv-formal and property checking", "impl", "taught", "verify2--formal-verification", [], "Proving instructions correct."),
    ("coremark", "CoreMark", "The standard embedded benchmark", "impl", "run", "multicycle--measured-coremark", [], "Ported to the testbenches; CoreMark/MHz for each core."),
    ("ppa", "PPA", "Synthesis area and timing (Yosys)", "impl", "run", "ppa", [], "Yosys numbers for the cores in this book."),
    # ---- multi-core (Volume 5) ----
    ("mcwhy", "Why multi-core", "Power wall, Amdahl, harts, SMP and AMP", "multicore", "taught", "mcwhy", [], "What parallel hardware buys, and what a core must change to join a cluster."),
    ("consistency", "Consistency in hardware", "Store buffers, FENCE cost, litmus tests", "multicore", "run", "consistency", ["mp-programs"], "Where reordering comes from; litmus tests measured on the RTL and QEMU."),
    ("mesi", "Coherence protocols", "MSI, MESI, MOESI; snooping and directories", "multicore", "built", "coherence", ["mp-tests-2h-64s-lat0", "mp-tests-4h-4s-lat0", "mp-tests-4h-64s-lat6"], "The invariants and the protocols, with a MESI cache in RTL."),
    ("cohic", "Coherent interconnects", "TileLink TL-C, ACE, CHI, P-Mesh", "multicore", "map", "interconnects", [], "How SiFive, Andes, XiangShan, OpenPiton and CVA6 clusters keep caches coherent."),
    ("locks", "Locks and barriers", "Spinlocks, ticket locks, barriers, false sharing", "multicore", "built", "locks", ["mp-programs"], "Four correct counters and a racy one, measured on 1, 2 and 4 harts."),
    ("ipi", "Inter-processor interrupts", "CLINT msip, SBI IPI, RFENCE, HSM", "multicore", "built", "ipi", ["mp-programs"], "Waking harts, remote fences and booting many harts."),
    ("cluster", "Coherent cluster", "N harts, MESI L1s, snooping bus", "multicore", "built", "cluster", ["mp-tests-2h-64s-lat0", "mp-tests-4h-4s-lat0", "mp-tests-4h-64s-lat6"], "The reference core times four, readable in an afternoon."),
    ("mpverify", "Multi-core verification", "Golden memory, invariants, random programs", "multicore", "built", "mpverify", ["mp-random-4h-4s-lat0", "mp-random-4h-4s-lat7", "mp-random-2h-64s-lat3"], "Five checkers on every clock; three protocol bugs found and fixed."),
    ("mpperf", "Multi-core performance", "Speed-up, load balance, false sharing", "multicore", "run", "mpperf", [], "What four harts buy, measured."),
    # ---- system-on-chip (Volume 6) ----
    ("socarch", "SoC anatomy", "Memory map, Wally, CVA6, Cheshire", "soc", "built", "socarch", ["soc-programs"], "The SoC built in this book, block by block, against the open SoCs of industry."),
    ("buses", "AXI4, AXI-Lite, APB", "and AHB, TileLink, CHI", "soc", "built", "buses", ["soc-programs"], "Channels, handshakes, bursts; the AXI-Lite to APB bridge in RTL."),
    ("storebuf", "Store buffer", "TSO in hardware, forwarding, drain", "soc", "built", "storebuf", ["soc-programs"], "The SB litmus test relaxes 188 times in 400; a fence forbids it."),
    ("l2dir", "Non-blocking L2 + directory", "MSHRs, hit under miss, back-invalidation", "soc", "built", "l2dir", ["soc-rt-2h", "soc-rt-4h-tiny"], "A home node that probes only the sharers."),
    ("dramaxi", "DRAM over AXI4", "IDs, out-of-order data, write-back buffer", "soc", "built", "dramaxi", ["soc-rt-2h"], "What a miss costs with a 20-clock memory."),
    ("plicrtl", "PLIC in RTL", "Priorities, contexts, claim and complete", "soc", "built", "plic", ["soc-programs"], "QEMU-virt-compatible PLIC routing DMA, UART and GPIO interrupts."),
    ("periph", "UART, SPI flash, GPIO, watchdog", "16550, XIP, edge interrupts, two-stage WDT", "soc", "built", "periph", ["soc-programs"], "Devices with real pins and the behaviour drivers expect."),
    ("bootflow", "Boot ROM and boot flow", "Straps, flash header, DMA copy, IPIs", "soc", "built", "bootflow", ["soc-programs"], "Every SoC run boots from flash through this ROM."),
    ("dmaio", "DMA and I/O coherence", "Coherent versus non-coherent DMA", "soc", "built", "dmaio", ["soc-programs"], "Stale and dirty cached copies handled in hardware, measured."),
    ("socverify", "SoC verification", "Eight checkers, riscv-tests, random programs", "soc", "built", "socverify", ["soc-random-4h-tiny", "soc-random-2h"], "System-level regression with invariants on every clock."),
    ("tosilicon", "From RTL to a chip", "Clocks, CDC, UPF, DFT, debug, timing", "soc", "map", "tosilicon", [], "The checklist between verified RTL and tape-out."),
    ("jtagdebug", "JTAG debug and GDB", "riscv-dbg, debug mode, triggers, OpenOCD", "soc", "built", "jtagdebug", ["soc-openocd", "soc-programs"], "GDB breakpoints, watchpoints and stepping on the RTL through JTAG."),
    ("opensbi", "OpenSBI on the SoC", "Device tree, SBI, S-mode payload", "soc", "built", "opensbi", ["soc-opensbi-2h"], "OpenSBI 1.5.1 boots on 2 harts; the SBI tested from S-mode."),
    ("socperf", "SoC performance", "CoreMark through L1, L2 and DRAM", "soc", "built", "l2dir--measured-coremark-on-the-soc-tests-run-soc-corem", ["soc-coremark"], "CoreMark/MHz on the SoC under four cache and DRAM configurations, checksums validated."),
    ("noc", "Crossbar, NoCs, chiplets", "AXI4 crossbar RTL, ring, mesh, UCIe", "soc", "built", "noc", ["xbar"], "How large SoCs connect agents and dice, and what this SoC would change to scale."),
    ("fpgabuild", "On an FPGA board", "Arty A7: clocks, QSPI boot, JTAG, Linux path", "soc", "built", "fpgabuild", ["fpga-sim"], "The board top simulated at 115200 baud; Vivado script and constraints ready."),
    ("signoff", "Sign-off", "Lint, bus checkers, Spike lock-step, synthesis", "soc", "built", "signoff", ["soc-cosim", "lint"], "The audit, and every check one command away."),
    # ---- design for test (Volume 20) ----
    ("dftfaults", "Fault models and test economics", "Stuck-at, transition, cell-aware, yield, DPPM", "pd", "taught", "dftfault", [], "Which defects each model catches and what escapes; Williams-Brown with worked numbers."),
    ("scandft", "Scan design and insertion", "Mux-D scan, chains, lockup latches, test DRC", "pd", "built", "scandesign", [], "Scan rules and their fixes; scan registers graded in the Proving Ground."),
    ("atpgdft", "ATPG algorithms", "D-calculus, PODEM, FAN, SAT, compaction", "pd", "run", "atpgalg", [], "The algorithms by hand; PODEM runs in the Workbench's ATPG tool."),
    ("atspeeddft", "At-speed test and OCC", "LOS, LOC, clock controllers, test power", "pd", "built", "atspeed", [], "Launch and capture schemes; an OCC pulse gate in the Proving Ground."),
    ("compdft", "Test compression", "Decompressors, compactors, X-masking", "pd", "built", "dftcomp", [], "Why patterns compress; decompressor and X-masking compactor problems."),
    ("bistdft", "Memory and logic BIST", "March tests, repair, LFSR, MISR, STUMPS", "pd", "run", "mbistrep", [], "March algorithms, repair and LBIST; run in the Workbench's BIST tools."),
    ("jtagdft", "JTAG, IEEE 1500 and IJTAG", "TAP, wrappers, SIBs, ICL/PDL", "pd", "built", "jtagijtag", [], "The TAP controller, a data register and a SIB, graded by proof."),
    ("diagdft", "Diagnosis and in-system test", "Chain and logic diagnosis, ISO 26262, lifecycle", "pd", "taught", "diagnosis", [], "From fail logs to yield learning, and DFT in the field."),
    # ---- physical implementation (Volume 21) ----
    ("floorpi", "Floorplan and power grid", "Utilisation, macros, IR drop, EM, power gating", "pd", "taught", "pifloor", [], "Die sizing, macro rules and the power delivery network."),
    ("placepi", "Placement, CTS and routing", "Optimisation moves, congestion, skew, antennas", "pd", "run", "piplace", [], "Each step with its knobs; run on SKY130 by the Workbench's place-and-route tool."),
    ("closepi", "Timing closure and sign-off", "Correlation, fix order, hold, ECO, tape-out", "pd", "taught", "piclose", [], "The playbook for the last weeks before tape-out."),
    ("adv3dpi", "Advanced nodes, packages and 3D", "Multi-patterning, backside power, bumps, chiplets", "pd", "taught", "piadv", [], "What FinFET and nanosheet nodes, flip chip and stacking change."),
    # ---- analog and mixed-signal (Volume 22) ----
    ("gmidams", "Analog design method", "gm/ID, noise, stability, matching", "ana", "taught", "amsgmid", [], "Sizing from lookup tables, noise budgets, compensation and layout matching."),
    ("convams", "Data converters in depth", "SAR, sigma-delta, pipeline, interleaving, DACs", "ana", "built", "amssar", [], "Architectures and specs; SAR logic, modulators and DWA in the Proving Ground."),
    ("pllams", "PLL and oscillator design", "Loop dynamics, phase noise, fractional-N, ADPLL", "ana", "built", "amspll", [], "Loop bandwidth and noise; lock detection and frequency counting graded by proof."),
    ("intams", "Mixed-signal integration", "RNM, calibration, sensors, ESD, analog IP", "ana", "taught", "amsrnm", [], "Verifying and integrating analog blocks in a digital SoC."),
    # ---- formal and compliance (Volume 23) ----
    ("mcfv", "Model checking", "BMC, k-induction, IC3/PDR, abstraction", "impl", "run", "fvbasics", [], "How the engines work; the Proving Ground runs them in the browser."),
    ("eqfv", "Equivalence and formal apps", "LEC, SEC, connectivity, X-prop, CDC", "impl", "taught", "fvequiv", [], "Combinational and sequential equivalence and packaged formal apps."),
    ("signfv", "Formal sign-off", "Test plans, coverage, mutation, liveness", "impl", "built", "fvsignoff", [], "When a block is done by proof; arbiter and FIFO property sets."),
    ("compfv", "Protocol compliance", "VIP, AXI rules, coherence, CHI, PCIe/USB compliance", "impl", "built", "paxirules", [], "Every AXI rule as a property, coherence invariants and certification."),
    # ---- hardware security and cryptography (Volume 24) ----
    ("shacry", "SHA-256 and SHA-512", "Padding, round functions, engines, SHA-3", "sec", "built", "crysha", [], "Round functions and a full round graded by proof; throughput sizing."),
    ("aescry", "AES-128 and AES-256", "Round steps, S-box, key expansion, modes", "sec", "built", "cryaes", [], "xtime, MixColumns, ShiftRows and key-schedule steps graded by proof."),
    ("pkcry", "RSA and elliptic curves", "Montgomery, CRT, ECDSA, Ed25519", "sec", "taught", "cryrsa", [], "Big-number accelerators and their side-channel care."),
    ("keycry", "Randomness, OTP and keys", "TRNG, DRBG, eFuse, anti-fuse, PUF, key slots", "sec", "built", "cryotp", [], "OTP write-once logic and entropy health tests graded by proof."),
    ("bootcry", "Secure boot end to end", "ROM steps, manifests, anti-rollback, revocation, attestation", "sec", "built", "cryboot", [], "Every boot stage and failure path; boot checks in the Proving Ground."),
    ("pqccry", "Post-quantum cryptography", "ML-KEM, ML-DSA, SLH-DSA, LMS, CNSA 2.0", "sec", "built", "pqc", [], "Standards, sizes, NTT and Keccak kernels; an NTT butterfly graded by proof."),
    # ---- above RTL: HLS and hardware generators (Volume 25) ----
    ("hlsth", "How HLS works", "Scheduling, binding, pipelining, initiation interval", "impl", "taught", "hlssched", [], "From a dataflow graph to a schedule; II = ceil(D/T)."),
    ("hlsind", "C++ HLS in industry", "Vitis HLS, Catapult, Stratus, directives, co-simulation", "impl", "taught", "hlscpp", [], "HLS-friendly C++, the common directives and how to read the reports."),
    ("xls", "Google XLS and DSLX", "DSLX, IR, opt, codegen, procs, quickcheck", "impl", "run", "xlsflow", [], "Every command run on a pinned XLS release; CRC-32 taken from DSLX to gates."),
    ("chis", "Chisel and generators", "Chisel, CIRCT, SpinalHDL, Amaranth, PipelineC, Bluespec", "impl", "taught", "chisel", [], "Generator languages compared, with the same counter in three of them."),
    ("cocotbt", "cocotb and generated-RTL verification", "cocotb, VUnit, pyuvm, equivalence of generated RTL", "impl", "run", "genverify", [], "cocotb tests on XLS-generated RTL pass on Icarus; DSLX problems proved equal to XLS output."),
    ("lablap", "Your laptop lab", "VS Code, OSS CAD Suite, RTL Studio, WSL, XLS", "impl", "run", "laptoplab", [], "Windows and Linux, every command written out."),
    # ---- standards now (Vol 10) and AI hardware now (Vol 8) ----
    ("memstd", "HBM3E, HBM4 and LPDDR6", "JESD270-4, JESD209-6, sizing a memory system", "io", "taught", "memnow", [], "What each new generation changed and what it means for the controller and PHY."),
    ("linkstd", "PCIe 7.0, CXL 4.0, UCIe 3.0, 1.6T Ethernet", "128 GT/s, bundled ports, 64 GT/s chiplets, 200G lanes", "io", "taught", "linknow", [], "The current version of every link standard and the design consequences."),
    ("llmhw", "LLM inference hardware", "Prefill, decode, KV cache, batching, speculative decoding", "uarch", "run", "llminfer", [], "A throughput model run for a 70B model: why decode is bandwidth-bound."),
    ("fp4", "FP8, microscaling and FP4", "E4M3, E5M2, MXFP4, NVFP4", "uarch", "run", "lowprec", [], "Block-scaled 4-bit formats measured against INT8."),
    ("attn", "Attention in hardware", "Tiling, online softmax, FlashAttention", "uarch", "taught", "attnhw", [], "Why the N x N matrix never leaves the chip."),
    ("aifab", "AI scale-up and scale-out", "NVLink, UALink, Ultra Ethernet, collectives", "io", "taught", "aifabric", [], "Parallelism, its traffic and the fabrics that carry it."),
    # ---- emulation to production (Vol 26) ----
    ("emu", "Emulation and FPGA prototyping", "Palladium, ZeBu, Veloce, HAPS, transactors, speed bridges", "impl", "taught", "emul", [], "Running the SoC at megahertz before tape-out."),
    ("bringupl", "Bring-up and silicon debug", "Power-on order, JTAG, scan dump, trace, FIB", "impl", "taught", "silbringup", [], "The first days with first silicon, step by step."),
    ("charq", "Characterisation and qualification", "Shmoo, corner lots, HTOL, ESD, latch-up, AEC-Q100", "impl", "taught", "charact", [], "From a working part to a product with a datasheet."),
    ("prod", "Yield ramp and production test", "Poisson yield, wafer sort, final test, SLT, PAT", "impl", "taught", "yieldramp", [], "What testing costs and how yield is learned."),
    # ---- PDKs, libraries and memory IP (Vol 27) ----
    ("pdkt", "What a PDK contains", "Models, rule decks, extraction, layer maps, corners", "pd", "taught", "pdk", [], "Every file in a PDK and the tool that reads it."),
    ("cells", "Standard-cell libraries", "Tracks, cell set, Vt flavours, views", "pd", "taught", "stdcell", [], "The library choices that set a block's PPA."),
    ("charl", "Characterisation and Liberty", "NLDM, CCS, LVF, setup and hold bisection", "pd", "taught", "libchar", [], "How the numbers in a .lib are made."),
    ("sramc", "SRAM and memory compilers", "6T margins, assists, periphery, compilers, 8T, ROM", "pd", "taught", "sram", [], "Why SRAM sets Vmin, and what a compiler delivers."),
    ("ipbuy", "Choosing and integrating IP", "Silicon proof, compliance, royalties, integration checks", "soc", "taught", "ipselect", [], "Build or buy, and how to integrate without surprises."),
    # ---- architecture, performance modelling and NoCs (Vol 28) ----
    ("archm", "Architecture decisions with models", "Workloads, top-down, SimPoint, DSE, specifications", "uarch", "taught", "archflow", [], "From workloads to a specification, with the cheapest model that answers."),
    ("queues", "Analytic performance models", "Amdahl, Gustafson, Little's law, M/M/1, roofline", "uarch", "run", "analytic", [], "A queue simulated and checked against theory."),
    ("simmod", "Performance simulators", "gem5, SystemC TLM-2.0, trace-driven cache model", "uarch", "run", "perfmodel", [], "A cache model run on tiled and naive matrix multiply."),
    ("noc", "Networks-on-chip", "Mesh, XY routing, wormhole, credits, VCs, deadlock, QoS", "soc", "built", "nocbasics", [], "Routers and flow control, with XY routing, credits and a QoS regulator graded in the Proving Ground."),
    # ---- power, package and integrity (Vol 29) ----
    ("pwrsign", "Power analysis and sign-off", "Switching, glitch, leakage, vector and vectorless, accuracy by stage", "sec", "taught", "poweranalysis", [], "From an estimate to sign-off, and what each stage gets wrong."),
    ("irem", "IR drop and electromigration", "Static and dynamic drop, decap, Black's equation", "sec", "taught", "emir", [], "Keeping the supply up and the wires alive."),
    ("pkg", "Packages and chiplets", "FCBGA, fan-out, CoWoS, EMIB, Foveros, hybrid bonding", "pd", "taught", "pkgbasics", [], "From wire bond to hybrid bonding, with pitches and bandwidths."),
    ("sipi", "Signal and power integrity, thermal", "Eyes, S-parameters, target impedance, decap, heat path", "sec", "taught", "pdn", [], "The die, package and board as one electrical and thermal system."),
    # ---- functional safety (Vol 30) ----
    ("iso26262", "ISO 26262 for chips", "ASILs, decomposition, part 11, safety lifecycle", "sec", "taught", "fusaintro", [], "What the standard asks of a semiconductor."),
    ("fmetrics", "Safety metrics and FMEDA", "SPFM, LFM, PMHF, dependent failures", "sec", "taught", "fusametrics", [], "The numbers an assessor checks, and how they are computed."),
    ("fmech", "Safety mechanisms", "Lockstep, TMR, ECC, watchdogs, BIST, fault injection", "sec", "built", "fusamech", [], "Lockstep, voting and a windowed watchdog graded by formal proof."),
    # ---- Linux on the SoC (Vol 31) ----
    ("linuxrv32", "RV32 Linux on QEMU", "OpenSBI, rv32_defconfig, nolibc init", "sw", "run", "linuxqemu", [], "Built and booted here, with the boot log in the chapter."),
    ("dts", "The SoC's device tree", "Bindings, PLIC contexts, compatible strings, dtc", "sw", "run", "dtsoc", [], "Generated from the RTL memory map and compiled with dtc."),
    ("lxdrv", "Linux drivers for the SoC", "gpiolib, irq_chip, watchdog core", "sw", "run", "atlasdrv", [], "Two platform drivers compiled against Linux 6.12."),
    ("aia", "AIA, IMSIC and APLIC", "MSIs, interrupt files, virtualisation", "priv", "taught", "aiaint", [], "The interrupt architecture for large and virtualised RISC-V systems."),
    ("iommu", "The RISC-V IOMMU", "Device context, page tables, queues, ATS", "priv", "taught", "riommu", [], "Confining DMA, and pass-through for virtual machines."),
    ("rtosp", "Porting Zephyr and FreeRTOS", "Timer, PLIC, console, board files", "sw", "taught", "rtosport", [], "The short list of pieces for a new SoC."),
    # ---- RTL quality and tape-out (Vol 32) ----
    ("rtlq", "RTL coding guidelines", "Latches, widths, resets, clocks, FSMs, structure", "impl", "taught", "rtlrules", [], "The rules every downstream tool depends on."),
    ("lint", "Lint", "Verilator, Verible, Slang, commercial lint, waivers", "impl", "run", "lintflow", [], "A real lint run on six classic mistakes, and the clean fix."),
    ("signoffq", "Reviews, CI and tape-out", "Checklists, regressions, sign-off evidence, ECOs, steppings", "impl", "taught", "tochecklist", [], "How a team ships a chip without assuming anything."),
    # ---- AI in EDA (Vol 13) and business (Vol 16) ----
    ("aieda", "Machine learning in EDA", "Prediction, DSO.ai and Cerebrus, the AlphaChip debate", "eda", "taught", "mleda", [], "What is in production and what is still argued over."),
    ("llmhw2", "LLMs for RTL and verification", "VerilogEval, RTLLM, ChipNeMo, rules for teams", "eda", "taught", "llmrtl", [], "Useful assistants, unreliable authors."),
    ("biz", "Chip business models and cost", "Fabless, IP, foundry; unit cost, NRE, price", "prac", "run", "bizcost", [], "A unit-cost and break-even model run for two chips."),
    ("startup", "Funding a chip start-up", "Stages, investors, India's DLI and Semicon 2.0", "prac", "taught", "bizfund", [], "From seed to production silicon."),
]

def render(name, tagline, author, vols, where, ev, stats, search, checks, problems):
    def tile(t):
        key, nm, full, cat, depth, target, evs, line = t
        exists = target in where
        href = f"vol{where[target]}.html#{target}" if exists else ""
        evh = []
        for e in evs:
            if e in ev:
                p, f = ev[e]
                evh.append(f'<span class="ev {"ok" if f == 0 else "bad"}" title="tests run on the RTL in this repository when the site was built">{html.escape(e)} {p}/{p+f}</span>')
        loc = f'<span class="loc">Vol {where[target]}</span>' if exists else '<span class="loc soon">in progress</span>'
        tag = "a" if exists else "div"
        return (f'<{tag} class="tile d-{depth}" data-cat="{cat}" data-depth="{depth}" data-k="{html.escape((nm + " " + full + " " + line).lower())}"'
                f'{f" href={chr(34)}{href}{chr(34)}" if exists else ""}><div class="tn">{html.escape(nm)}</div>'
                f'<div class="tf">{html.escape(full)}</div><div class="tl">{html.escape(line)}</div>'
                f'<div class="tm">{loc}<span class="dp">{DEPTH[depth]}</span>{"".join(evh)}</div></{tag}>')
    missing = [t[0] for t in T if t[5] not in where]
    if missing: print("catalogue: in progress (no target yet):", ", ".join(missing))
    VECTORS = {"testfloat"}                       # counts of test vectors, not of test programs
    tests_p = sum(p for k, (p, f) in ev.items() if k not in VECTORS); tests_f = sum(f for k, (p, f) in ev.items() if k not in VECTORS)
    cats = "".join(f'<button class="chip" data-f="{c}">{html.escape(n)}</button>' for c, n in CATS)
    depths = "".join(f'<button class="chip dchip d-{d}" data-d="{d}">{html.escape(n)}</button>' for d, n in DEPTH.items())
    sections = []
    for c, n in CATS:
        ts = [t for t in T if t[3] == c]
        sections.append(f'<section class="cgroup" data-cat="{c}"><h3>{html.escape(n)} <span>{len(ts)}</span></h3>'
                        f'<div class="tiles">{"".join(tile(t) for t in ts)}</div></section>')
    paths = [
        ("From a transistor to a computer", ["charge", "mosfet", "cmosinv", "cmosgates", "combo", "arith", "seq", "timing", "fsm", "memories", "computer"]),
        ("Become an RTL designer", ["boolean", "combo", "seq", "timing", "fsm", "fifocdc", "hdl", "dvbasics", "chipflow"]),
        ("Build your first core", ["start", "formats", "instructions", "single-cycle", "pipeline", "verification"]),
        ("Write bare-metal and OS code", ["functions", "toolchain", "traps", "privmodes", "strap", "vm", "boot", "minikernel"]),
        ("Make it fast", ["performance", "pipeline", "multicycle", "bpred", "caches", "superscalar", "ooo"]),
        ("Compute with it", ["mext", "fext", "fpurtl", "vext", "vprog", "vecrtl", "bext", "crypto"]),
        ("Go multi-core", ["mcwhy", "consistency", "coherence", "interconnects", "locks", "ipi", "cluster", "mpverify", "mpperf"]),
        ("Build a complete SoC", ["socarch", "buses", "storebuf", "l2dir", "dramaxi", "plic", "periph", "bootflow", "dmaio", "socverify", "tosilicon"]),
        ("Verify like industry", ["verification", "verify2", "archtest", "riscvdv", "vtools", "mpverify"]),
    ]
    PCOL = ["linear-gradient(90deg,#22b8cf,#5b95f5)", "linear-gradient(90deg,#e2b65a,#f07a6a)", "linear-gradient(90deg,#5b95f5,#b07ce8)",
            "linear-gradient(90deg,#12946a,#22b8cf)", "linear-gradient(90deg,#f07a6a,#e2b65a)"]
    ph = []
    for title, ids in paths:
        steps = "".join(f'<li><a href="vol{where[i]}.html#{i}">{html.escape(next((s["t"] for s in search if s["h"].endswith("#" + i)), i))}</a></li>'
                        for i in ids if i in where)
        ph.append(f'<div class="path" style="--pc:{PCOL[len(ph) % len(PCOL)]}"><h4>{html.escape(title)}</h4><ol>{steps}</ol></div>')
    idx = json.dumps(search + [dict(t=t[1] + " — " + t[2], v=where.get(t[5], 0), h=f"vol{where[t[5]]}.html#{t[5]}", k="topic")
                               for t in T if t[5] in where], separators=(",", ":")).replace("</", "<\\/")
    ICON = {
        19: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M9 2h6"/>',
        20: '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3M9 12l2 2 4-4"/>',
        21: '<rect x="3" y="3" width="18" height="18" rx="1"/><path d="M3 9h7v12M10 13h11M14 3v10"/>',
        22: '<path d="M2 12c2.5-6 5-6 7.5 0s5 6 7.5 0 3.5-4 5-3"/>',
        23: '<path d="M12 2l8 4v6c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
        32: '<path d="M4 4h16v16H4z"/><path d="M8 9l2 2 4-4"/><path d="M8 15h8"/>',
        31: '<path d="M12 3c-3 0-4 3-4 6v3l-2 4h12l-2-4V9c0-3-1-6-4-6z"/><path d="M9 20h6"/>',
        30: '<path d="M12 3l7 3v6c0 4-3 7-7 9-4-2-7-5-7-9V6z"/><path d="M9 12l2 2 4-4"/>',
        29: '<rect x="6" y="6" width="12" height="12" rx="1"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
        28: '<circle cx="6" cy="6" r="2"/><circle cx="18" cy="6" r="2"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/><path d="M8 6h8M8 18h8M6 8v8M18 8v8"/>',
        27: '<rect x="4" y="4" width="16" height="16" rx="1"/><path d="M4 10h16M4 16h16M10 4v16M16 4v16"/>',
        26: '<path d="M4 20V10l4-4 4 4 4-4 4 4v10z"/><path d="M8 20v-5h8v5"/>',
        25: '<path d="M4 18h16"/><path d="M6 14h12"/><path d="M8 10h8"/><path d="M12 3v4"/><path d="M10 5l2-2 2 2"/>',
        24: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/><circle cx="12" cy="16" r="1.5"/>',
        18: '<path d="M4 7h16M4 12h10M4 17h16"/><path d="M17 9l3 3-3 3"/>',
        17: '<path d="M9 12l2 2 4-4"/><path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/>',
        9: '<path d="M3 17l5-10 4 8 3-5 6 7"/>',
        10: '<path d="M2 12h4l3-7 4 14 3-7h6"/>',
        11: '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/>',
        12: '<rect x="4" y="4" width="16" height="16"/><path d="M4 9h16M4 15h16M9 4v16M15 4v16"/>',
        13: '<circle cx="6" cy="6" r="2"/><circle cx="18" cy="6" r="2"/><circle cx="12" cy="18" r="2"/><path d="M8 6h8M7 8l4 8M17 8l-4 8"/>',
        14: '<path d="M4 6l5 6-5 6M12 18h8"/>',
        15: '<circle cx="12" cy="12" r="3"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M5 5l3 3M16 16l3 3M19 5l-3 3M8 16l-3 3"/>',
        16: '<path d="M4 20h16M6 20V9l6-5 6 5v11M10 20v-6h4v6"/>',
        7: '<path d="M2 12c2-6 4-6 6 0s4 6 6 0 4-6 6 0"/>',
        8: '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 8h8v8H8z"/>',
        0: '<path d="M8 3v6M16 3v6M8 15v6M16 15v6"/><rect x="5" y="9" width="14" height="6" rx="1"/>',
        1: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
        2: '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 13 9 5 9-5"/>',
        3: '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3Z"/><path d="m9 12 2 2 4-4"/>',
        4: '<path d="m12 14 4-4"/><path d="M3.5 18a9 9 0 1 1 17 0"/>',
        5: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
        6: '<rect x="2" y="4" width="20" height="16" rx="2"/><rect x="5" y="7" width="6" height="5" rx="1"/><path d="M14 8h5M14 11h5M5 16h14"/>',
        "map": '<path d="m9 4-6 2v14l6-2 6 2 6-2V4l-6 2-6-2Z"/><path d="M9 4v14M15 6v14"/>',
        "book": '<path d="M4 4h6a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4Z"/><path d="M20 4h-6a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h7Z"/>',
        "pen": '<path d="M4 20h4L19 9l-4-4L4 16v4Z"/><path d="m13 7 4 4"/>',
        "check": '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
        "code": '<path d="m8 8-4 4 4 4M16 8l4 4-4 4M13 6l-2 12"/>',
        "suites": '<path d="M9 6h11M9 12h11M9 18h11"/><path d="m3 6 1.5 1.5L7 5M3 12l1.5 1.5L7 11M3 18l1.5 1.5L7 17"/>',
        "proof": '<path d="M5 5h14v14H5z"/><path d="m8 12 3 3 5-6"/><path d="M5 9h3M16 5v3"/>',
        "harts": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    }
    VCOL = {32: "#4fc3b0", 31: "#f2c14e", 30: "#f06a5a", 29: "#e0b04a", 28: "#58c48a", 27: "#9a86ff", 26: "#5aa8e8", 25: "#7fc8f0", 24: "#e9b45a", 23: "#7c6cff", 22: "#e3a857", 21: "#4fb3a9", 20: "#d9607a", 19: "#0091ff", 18: "#e5484d", 17: "#2fbf8f", 0: "#8f6cf5", 7: "#e2b65a", 8: "#f07a6a", 9: "#5ad1a0", 10: "#6aa8f0", 11: "#f0a05a", 12: "#b98af5", 13: "#5ac8e2", 14: "#e2d15a", 15: "#f06aa8", 16: "#9ab0c8", 1: "#22b8cf", 2: "#e2b65a", 3: "#5b95f5", 4: "#f07a6a", 5: "#5ad6a4", 6: "#b07ce8"}
    def svg(k): return f'<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[k]}</svg>'
    live = [v for v in vols if not v.get("empty")]
    themes = "".join(f'<a class="theme" style="--tc:{VCOL[v["n"]]}" href="vol{v["n"]}.html">{svg(v["n"])}<span>{html.escape(v.get("short", v["title"]))}</span><small>VOL {v["n"]}</small></a>'
                     for v in live)
    mm = []
    for v in live:
        parts, cur = [], None
        for t in v["toc"]:
            if t[0] == "part": cur = dict(t=t[2], c=[]); parts.append(cur)
            elif t[0] == "ch":
                if cur is None: cur = dict(t="", c=[]); parts.append(cur)
                cur["c"].append([t[1], t[2]])
        mm.append(dict(n=v["n"], t=v["title"], s=v.get("short", v["title"]), d=v.get("sub", ""), c=VCOL[v["n"]], p=parts))
    mmjson = json.dumps(mm, separators=(",", ":")).replace("</", "<\\/")
    body = f'''
<div class="topbar"><a class="mark" href="index.html">{html.escape(name)}</a>
  <nav><a href="#mindmap">Volumes</a><a href="#paths">Learning paths</a><a href="#map">Every topic</a><a href="https://github.com/snmcgs03/silicon-atlas" target="_blank" rel="noopener">Source &#8599;</a></nav>
  <a class="btn-gold" href="vol1.html">Start reading &#8594;</a></div>
<header class="hero navy-bg on-navy">
  <div class="hero-in">
    <div class="hero-l">
      <span class="pillk">The executable chip-design book &#183; by {html.escape(author)}</span>
      <h1><span class="g1">Silicon</span><span class="g2">Atlas</span></h1>
      <div class="flow"><span class="a">First bit</span><i></i><span class="b">Out-of-order</span>
        <span class="a">One hart</span><i></i><span class="b">Coherent multi-core</span>
        <span class="a">Specification</span><i></i><span class="b">Verified SoC</span></div>
      <p class="tag">{html.escape(tagline)}. Every listing assembled, every core tested against the official suites and golden models.</p>
      <div class="search"><input id="q" type="search" placeholder="Search every chapter and topic: 'MESI', 'page table', 'vsetvli', 'forwarding'" autocomplete="off" aria-label="Search"><div id="qres" hidden></div></div>
      <div class="ctas"><a class="btn-gold" href="vol1.html">Start with Volume 1 &#8594;</a><a class="btn-ghost" href="#map">Browse every topic</a><a class="btn-ghost" href="https://github.com/snmcgs03/silicon-atlas" target="_blank" rel="noopener">Source code &#8599;</a></div>
    </div>
    <aside class="hcard hud">
      <div class="top">{len(live)} volumes &#183; {stats["chapters"]} chapters</div>
      <h2>One book, one reference core,<br>from fresher to architect</h2>
      <p class="core">RV32IMAFDC &#183; B &#183; Zve32f &#183; Sv32 &#183; 4-hart MESI &#183; directory L2 &#183; AXI SoC</p>
      <div class="sep">The volumes</div>
      <div class="themes">{themes}</div>
    </aside>
  </div>
</header>
<section class="band navy-bg on-navy" id="mindmap"><div class="band-in">
  <div class="sechead"><span class="pillk">The volumes</span><h2>The whole book <em>on one page</em></h2><div class="diamond"><i></i></div>
    <p>Volumes 0-6 climb from one transistor to a verified multi-core SoC; 7 and 8 build DSP and accelerator hardware; 9-16 take it to industry. Pick a volume on the ring: its parts and chapters open beside it.</p></div>
  <div class="mm"><svg id="mmring" data-ch="{stats["chapters"]}" viewBox="-470 -470 940 940" role="img" aria-label="Mind map of the volumes"></svg>
    <div id="mmtree" class="mmtree" aria-live="polite"></div></div>
</div></section>
<script id="mm-data" type="application/json">{mmjson}</script>
<section class="band" id="paths"><div class="band-in">
  <div class="sechead"><span class="pillk">Learning paths</span><h2>Start where <em>you are</em></h2><div class="diamond"><i></i></div></div>
  <h3 style="margin-top:6px">Who you are, where to start</h3>
  <div class="paths-who">{"".join(f"<div><b>{html.escape(a)}</b><i>{html.escape(b)}</i><span>{html.escape(c)}</span></div>" for a, b, c in prereq.PATHS)}</div>
  <p style="color:var(--muted);font-size:14px">Every chapter opens with a <b>Before you read</b> strip naming the earlier chapters it builds on. The build refuses any chapter that depends on something later in the book, so reading front to back always works.</p>
  <h3>Pick a goal, follow the route</h3>
  <div class="paths">{"".join(ph)}</div>
</div></section>
<main class="cat band" id="map"><div class="band-in">
  <div class="sechead"><span class="pillk">The map</span><h2>Everything in the book</h2><div class="diamond"><i></i></div></div>
  <p class="lead">Each tile is one specification, extension or design technique. The coloured edge says how deep the book goes; the green badges are test suites passing on the RTL in this repository, measured when the site was built.</p>
  <div class="filters"><div class="row">{cats}</div><div class="row">{depths}<button class="chip clear" id="fclear">Show all</button></div></div>
  {"".join(sections)}
</div></main>
<footer class="foot navy-bg"><p><b>{html.escape(name)}</b> &#169; 2026 {html.escape(author)}. Every assembly listing is assembled at build time, the runnable ones are executed, and the RTL is the tested source.
  Built against the RISC-V ISA manuals (unprivileged and privileged), version 20260120.
  Text and figures: CC BY-SA 4.0. RTL, software and tools: Apache-2.0.
  Source, tests and history: <a href="https://github.com/snmcgs03/silicon-atlas" style="color:#c9b8ff">github.com/snmcgs03/silicon-atlas</a>.</p></footer>
<script id="search-index" type="application/json">{idx}</script>'''
    return body, len(T)

import json
