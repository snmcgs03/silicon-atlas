# Silicon Atlas

**From one transistor to a verified SoC, RISC-V inside: the executable chip-design book.**
By Shashank Nadig M.

[![Read online](https://img.shields.io/badge/read-online-9a7cff)](https://silicon-atlas.pages.dev/) [![Release](https://img.shields.io/github/v/tag/snmcgs03/silicon-atlas?label=release&color=22b8cf)](https://github.com/snmcgs03/silicon-atlas/tags) ![Text: CC BY-SA 4.0](https://img.shields.io/badge/text-CC%20BY--SA%204.0-lightgrey) ![Code: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)

Thirty-three volumes (0 to 32), three tested processor cores, an AXI crossbar, a streaming FFT and an INT8 systolic array, a coherent multi-core cluster, a complete SoC, a mini operating system and an RTOS, SKY130 synthesis with a Tiny Tapeout project, EDA algorithms you can run, design verification (SystemVerilog, UVM, formal), on-chip and off-chip protocols, static timing analysis, design for test, physical implementation, analog and mixed-signal design, formal verification with protocol compliance, hardware security and cryptography, design above RTL (HLS with Google XLS, Chisel and other generators, cocotb), emulation to production, PDKs and libraries, architecture and performance modelling with NoCs, power, package and integrity, functional safety, Linux on a RISC-V SoC, and RTL quality through tape-out,
built so that every claim can be checked: every assembly listing is assembled at build time,
every runnable example is executed (in the page's own simulator or on QEMU), every RTL listing
is the tested source, and every performance number comes from a script in `tests/`.

**Read it online: [silicon-atlas.pages.dev](https://silicon-atlas.pages.dev/)**:
a searchable catalogue of every topic, how deep the book goes on it, and the test evidence behind it.
Each volume is one self-contained page; every listing links back to its source file in this repository.
Offline: download the repository and open [`index.html`](index.html).

| Part | What it is |
|---|---|
| [Book](https://silicon-atlas.pages.dev/) | 33 volumes, 396 chapters; every listing tested |
| [Lessons](https://silicon-atlas.pages.dev/learn.html) | 1,908 lessons (every chapter section) in 17 domains, with 12 live widgets in key chapters |
| [Routes](https://silicon-atlas.pages.dev/tracks.html) | 13 role-based routes through the book, the Proving Ground and the Interview Room |
| [Proving Ground](https://silicon-atlas.pages.dev/lab.html) | 2,871 RTL and verification problems (implement, fix, debug, optimise, verify), graded by formal proof in the browser (Yosys/WebAssembly), with a waveform viewer for every counterexample |
| [Interview Room](https://silicon-atlas.pages.dev/interviews.html) | 935 questions with model answers and 1,851 follow-ups, in 14 areas, plus a timed mock-interview mode |
| [Workbench](https://silicon-atlas.pages.dev/playground.html) | 17 tools: synthesis, schematics with hierarchy and cross-probing, an FSM viewer, FPGA mapping, simulation and coverage, formal, STA, ATPG, scan, BIST, diagnosis, SPICE in the browser, and real SKY130 place-and-route (OpenROAD) |
| [My Atlas](https://silicon-atlas.pages.dev/me.html) | Your progress, streak, skill map and next steps, synced across devices with Google sign-in; 13 colour themes; route certificates with a verification link; an opt-in leaderboard |
| [Legend](https://silicon-atlas.pages.dev/start.html) | What is where; course packs for teachers; onboarding plans for teams |

[![Silicon Atlas: the home page](assets/home.png)](https://silicon-atlas.pages.dev/)

[![Volume 6, The SoC](assets/volume.png)](https://silicon-atlas.pages.dev/vol6.html)

| Volume | Contents |
|---|---|
| [0 · Fundamentals](vol0.html) | Electricity, the MOSFET, CMOS inverter and gates, fabrication, Boolean logic, combinational blocks, adders and multipliers, latches and flip-flops, static timing, FSMs, FIFOs and clock-domain crossing, memories (SRAM, DRAM, flash), SystemVerilog for synthesis, verification basics, the chip flow, a computer from parts |
| [1 · Foundations](vol1.html) | Numbers, RV32I, encodings, assembly, the ABI, the toolchain, a single-cycle core, a five-stage pipeline, machine-mode traps, verification |
| [2 · The Extensions](vol2.html) | Profiles, M, A and the RVWMO memory model, C and Zc*, B and Zbc, Zicond/Zifencei/counters/CMO/hints, RV64 and RV32E, IEEE 754, F/D, Zfh/Zfa/Zfinx/BF16, V and vector programming, scalar and vector crypto, CFI |
| [3 · The Privileged Architecture](vol3.html) | Modes, the CSR map, delegation, Sv32–Sv57, PMP/Smepmp, CLINT/PLIC/AIA, SBI and OpenSBI, a mini kernel on QEMU and RTL, H, debug and trace, the other Sm/Ss extensions |
| [4 · Microarchitecture](vol4.html) | Multi-cycle versus pipeline, precise traps, branch prediction, caches and TLB, superscalar and out-of-order (trace-driven model), real cores, co-simulation, synthesis; Part V: riscv-arch-test against Sail, riscv-dv, the verification toolbox, RISC-V today (RVA23 and the frontier) |
| [5 · Multi-core](vol5.html) | Why multi-core, consistency in hardware, MSI/MESI/MOESI, snooping and directories, TileLink/ACE/CHI and the industry's RISC-V clusters, locks and barriers, IPIs and SBI, a coherent 1-4 hart cluster in RTL, its verification and performance |
| [6 · The SoC](vol6.html) | SoC anatomy and memory map, AXI4/AXI-Lite/APB (and AHB, TileLink, CHI), store buffer (TSO, measured litmus), non-blocking inclusive L2 with a directory (MSHRs, hit under miss), DRAM over AXI4 (IDs, out-of-order data, write-back buffer), CLINT and PLIC, NS16550A UART, SPI NOR flash with XIP (single and quad), GPIO, watchdog, boot ROM and boot flow, DMA and I/O coherence, SoC verification, the road to silicon, JTAG debug (PULP riscv-dbg, debug mode, Sdtrig triggers, OpenOCD + GDB), OpenSBI on the SoC, on an FPGA board (Arty A7-100T build, road to Linux), sign-off (lint, bus checkers, Spike lock-step, synthesis) |
| [7 · DSP and Communications](vol7.html) | Sampling and ADC SQNR, DFT/FFT, a 64-point R2SDF FFT in RTL, fixed point, FIR/IIR/CIC, CORDIC and NCOs, modulation and BER, CRC and FEC (Viterbi, LDPC, polar), OFDM, 5G NR, MIMO and beamforming, FMCW radar, SDR |
| [8 · Accelerators](vol8.html) | Energy per operation, roofline, GPUs and SIMT, systolic arrays and NPUs (an INT8 array in RTL), quantisation and AI number formats, transformers in hardware, FPGA architecture, CGRAs and HLS |
| [9 · Analog, Mixed-Signal, Clocks](vol9.html) | Small-signal models, op-amps and OTAs, bandgap and LDO, SAR and sigma-delta ADCs, PLLs, I/O and ESD (ngspice + Python) |
| [10 · High-Speed Interfaces](vol10.html) | SerDes lanes, channels, FFE/CTLE/DFE, NRZ vs PAM4, 8b/10b and PRBS in RTL, PCIe/CXL/UCIe, DRAM PHYs, USB/Ethernet/MIPI/I2C/I3C/SPI/CAN |
| [11 · Low Power, Security, Safety](vol11.html) | Power techniques, UPF for this SoC and a sequencer in RTL, root of trust and SHA-256 RTL, CPA side channel and masking, ISO 26262 with lock-step and SECDED fault injection, aging |
| [12 · Physical Design and Tape-out](vol12.html) | SKY130 PDK, synthesis to real cells and STA, place and route, sign-off, scan and ATPG, a Tiny Tapeout project, post-silicon |
| [13 · Inside the EDA Tools](vol13.html) | Quine-McCluskey, BDD equivalence checking, static timing, quadratic placement and annealing, negotiated-congestion routing, all in Python |
| [14 · Embedded Software](vol14.html) | Bare-metal start-up and drivers, a preemptive RTOS on the RTL SoC, boot chain and device tree, the road to Linux |
| [15 · Emerging Hardware](vol15.html) | GAA, backside power, 3D; analog in-memory computing, photonic MZI meshes, transmon control with DRAG, neuromorphic |
| [16 · Practice and Review](vol16.html) | Engineering practice, die cost and chiplets, four case-study SoCs, cheat sheet, glossary, quiz bank |
| [17 · Design Verification](vol17.html) | Why and how to verify, verification plans, SystemVerilog types, OOP, threads and mailboxes, constrained random, functional coverage, SVA, formal, a layered FIFO testbench (run), UVM components, sequences, the register model, DPI, SoC-level verification, sign-off and closure |
| [18 · Protocols](vol18.html) | APB, AHB, AXI4/AXI-Lite, AXI-Stream, coherence (ACE, CHI), UART, SPI, I2C/I3C, CAN, JTAG, USB, Ethernet, PCIe, DDR, MIPI, die-to-die (UCIe), protocol VIP |
| [19 · Static Timing Analysis](vol19.html) | The timing model, cell and wire delay, setup/hold/recovery/removal/gating checks, clocks and generated clocks, I/O constraints, exceptions, OCV/AOCV/POCV, signal integrity, MCMM, latches and multicycle, reading reports, timing closure, the STA flow, low voltage, SoC constraints, macros and memories |
| [20 · Design for Test](vol20.html) | Test economics, fault models, scan design and insertion, ATPG algorithms, at-speed test and on-chip clock control, compression, test points, memory BIST and repair, logic BIST, JTAG, IEEE 1500 and IJTAG, diagnosis, in-system test for safety, tester patterns, testable RTL, chiplet and analog test, hierarchical DFT, secure test access |
| [21 · Physical Implementation](vol21.html) | Floorplanning, power grid with IR and EM, placement, CTS, routing, timing closure, physical verification, hierarchical and low-power implementation, sign-off and tape-out, extraction, advanced nodes, the flow itself, memories, I/O and package, reliability, DFM, 2.5D and 3D |
| [22 · Analog and Mixed-Signal Design](vol22.html) | gm/ID sizing, noise, stability and compensation, matching and layout, converter specifications, SAR, sigma-delta, pipeline and interleaved ADCs, PLL design, real-number models, calibration, sensors, analog IP integration, switched capacitors, references and LDOs, DACs, oscillators, the SerDes front end, ESD, bias circuits, filters |
| [23 · Formal Verification and Protocol Compliance](vol23.html) | How model checkers work, writing properties, abstraction and convergence, equivalence checking, formal apps, formal CDC and RDC, formal sign-off, VIP and certification, AXI rules as properties, coherence protocols, datapaths, security, serial-standard compliance, arbiter and FIFO proofs, liveness, CHI, SoC-level formal, open-source formal, bug patterns |
| [24 · Hardware Security and Cryptography](vol24.html) | Security goals and strength, SHA-256 and SHA-512, HMAC and key derivation, AES-128 and AES-256 with modes, RSA and elliptic curves, TRNG and DRBG, OTP, fuses, PUFs and key storage, secure boot end to end, post-quantum cryptography (ML-KEM, ML-DSA, SLH-DSA, LMS/XMSS, CNSA 2.0), side channels, the crypto subsystem, certification |
| [25 · Above RTL: HLS and Hardware Generators](vol25.html) | Why design above RTL, scheduling, binding and pipelining, C++ HLS in industry, Google XLS and DSLX (functions, procs, a CRC-32 from DSLX to gates), Chisel and CIRCT, SpinalHDL, Amaranth, PipelineC, Bluespec, verifying generated RTL (cocotb, equivalence), choosing an entry language, and a laptop lab with VS Code, OSS CAD Suite, RTL Studio and XLS |
| [26 · From Emulation to Production](vol26.html) | Hardware emulation, FPGA prototyping, software before silicon, the bring-up lab, silicon debug, characterisation and shmoo plots, qualification (JEDEC, AEC-Q100), yield ramp and production test |
| [27 · PDKs, Libraries and Memory IP](vol27.html) | What a PDK contains, standard-cell libraries, characterisation and Liberty (NLDM, CCS, LVF), SRAM bitcells and compilers, I/O and analog IP, choosing and integrating IP |
| [28 · Architecture, Performance Modelling and NoCs](vol28.html) | Workloads, Amdahl, Little and queueing, gem5 and SystemC/TLM, a trace-driven cache model, design-space exploration, specifications, performance validation, NoC topologies, routers, flow control, deadlock and QoS |
| [29 · Power, Package and Integrity](vol29.html) | Power analysis to sign-off, IR drop and electromigration, power and thermal budgets, packages and chiplets (CoWoS, EMIB, Foveros, hybrid bonding), signal and power integrity, thermal design |
| [30 · Functional Safety](vol30.html) | ISO 26262 for chips, ASILs and decomposition, SPFM, LFM and PMHF, safety mechanisms and lockstep, FMEDA and dependent failures, fault injection, SEooC and the safety manual, safety with security |
| [31 · Linux on a RISC-V SoC](vol31.html) | RV32 Linux 6.12 booted on QEMU with OpenSBI (log in the chapter), the SoC's device tree, kernel configuration, GPIO and watchdog drivers for this SoC, early-boot debugging, the AIA (APLIC, IMSIC), the RISC-V IOMMU, Zephyr and FreeRTOS ports |
| [32 · RTL Quality and Tape-out](vol32.html) | Coding guidelines, a real lint run, CDC/RDC sign-off flow, design reviews, version control and CI for hardware, the tape-out checklist, ECOs, spare cells and steppings |

## What is in the repository

```
index.html vol1-4.html   the site (generated by book/build.py; do not edit)
rtl/                     Volume 1: rv_core_single.sv (single-cycle), rv_core_pipe.sv (5-stage), shared units
rtl/mc/                  multi-cycle reference core: RV32IMAFDC + Zba/Zbb/Zbc/Zbs + Zicond + Zifencei
                         + Zve32f (VLEN 128), M/S/U modes, Sv32 MMU with optional TLB, 16-entry PMP;
                         mc_cache.sv (L1 cache)
rtl/fpu/                 IEEE 754 single/double FPU: unpack, one FMA datapath, divide/sqrt, one rounder
rtl/vec/                 vector unit (Zve32f, element-serial, shares the FPU) and vfrec7/vfrsqrt7 tables
rtl/mp/                  Volume 5: coherent cluster of N reference cores: mp_l1.sv (MESI L1), mp_bus.sv (snooping bus),
                         mp_cluster.sv; tb/tb_mp.sv with golden-memory, SWMR, data-value and atomicity checkers
rtl/vol0/                Volume 0 blocks: adders (ripple, lookahead, Kogge-Stone), Booth multiplier, priority encoder, barrel
                         shifter, LFSR, FSM, SECDED, round-robin arbiter, sync/async FIFOs, synchronizers, Atlas-8 computer
tb/vol0/                 tb_v0.sv: every Volume 0 block against a reference model
tools/vol0/              spice.py (ngspice device and gate measurements), adder_ppa.sh (Yosys gates and depth)
tb/dv/, rtl/dv/           Volume 17: SystemVerilog types, OOP, threads, a layered FIFO testbench, formal FIFO properties,
                         a UVM environment listing; tests/run_dv.sh runs them (Verilator, Yosys formal)
tools/lab/               Proving Ground: validate.py (proves every reference passes and every starter fails),
                         mutate.py (generates the Debug problems; only mutants Yosys refutes are kept)
book/data/               measured data the figures and tables read (vol0_spice.json, vol0_ppa.json)
book/prereq.py           what every chapter assumes; the build rejects a chapter that depends on a later one
rtl/dsp/                 Volume 7: dsp_fft_sdf.sv (64-point streaming FFT), dsp_blocks.sv (FIR, CORDIC, CRC-32); tools/dsp: vectors and measurements
rtl/periph/              Volume 6: peripheral subsystem (timer/PWM, I2C, RTC, pin mux); gen/ = generated from regs/periph.json
rtl/mbist/               Volume 12: March C- / MATS+ BIST controller and SRAM wrapper
formal/                  Volume 4: formal harnesses (properties live in the RTL under `ifdef FORMAL)
configs/socgen/           Volume 6: SoC configurations (YAML) for tools/socgen/socgen.py
constraints/             Volume 6: soc_top.sdc
rtl/acc/                 Volume 8: acc_systolic.sv (INT8 output-stationary systolic array); tools/acc: checks, quantisation, roofline
rtl/soc/soc_xbar.sv      AXI4 crossbar (NM x NS), tb/tb_xbar.sv
rtl/fpga/                atlas_arty_top.sv (Arty A7-100T board top), axi_bram.sv; fpga/arty_a7: XDC, build.tcl, make_image.sh
rtl/soc/                 Volume 6 SoC, one module per file, list in rtl/soc/soc.f: soc_top, soc_sb (store buffer),
                         soc_l2 (non-blocking directory L2 + home: MSHR per requester, AXI IDs, 4-line write-back buffer), soc_coh_mux, soc_apb (AXI-Lite to APB, 3 masters),
                         soc_rom, soc_testdev, soc_clint, soc_plic, soc_uart (16550), soc_spi (SPI NOR + XIP, quad 6Bh), soc_gpio,
                         soc_wdt, soc_dma, soc_sba (debug system bus access)
ip/pulp/                 vendored, unmodified, silicon-proven IP: riscv-dbg (Debug Module, JTAG DTM), common_cells,
                         tech_cells_generic (Solderpad 0.51; see ip/README.md)
tb/                      tb_soc.sv, bus_checkers.sv (AXI4/AXI-Lite/APB), soc_models.sv (SPI flash, UART terminal),
                         jtag_bfm.sv (JTAG/DMI model), jtag_dpi.cc (OpenOCD remote_bitbang)
sw/fpga/                 link_256k.ld (board image linker script)
sw/opensbi/              S-mode SBI test payload; tools/opensbi/gen_dts.py: the SoC's device tree
tools/openocd/soc.cfg    OpenOCD configuration; tools/synth/synth_soc.sh: sv2v + Yosys; lint/waivers.vlt
sw/soc/                  boot ROM (bootrom.S) and SoC programs (hello, dma, uart, gpio); tools/mkflash.py
sw/mp/                   bare-metal SMP runtime and programs (locks, message passing, IPIs, litmus, false sharing, speed-up)
rtl/p5/                  five-stage pipeline with precise M-mode traps and 4 branch predictors
tb/                      tb_top.sv (Volume 1 cores), tb_mc.sv (reference core: latency, cache, TLB options),
                         tb_p5.sv (pipeline with statistics)
sw/                      start.S, hello.c, mdemo.c, soft_muldiv.c, timer_irq.S, fpv_bench.S (FP/vector timing)
sw/kernel/               mini kernel: M firmware + S kernel (Sv32, syscalls, timer, demand paging) + U program
sw/sbi/                  S-mode payload booted by OpenSBI (RV64, QEMU)
sw/coremark/             CoreMark port for the testbenches (needs the CoreMark sources)
tests/                   runners for riscv-tests on every core, the kernel, co-simulation, experiments,
                         riscv-dv (run_riscv_dv.sh, dv_gen.py), riscv-arch-test (act/: Sail + ACT4 config, runner)
tools/                   bin2hex.py, qrun.py (run snippets on QEMU), cosim.py (lock-step vs Spike),
                         fp_random.py / v_random.py (random FP / vector programs), vasm_fix.py,
                         uarch_model.py (superscalar / out-of-order model), synth.sh (Yosys), trunc64.py
book/                    sources: vol1-4/*.html, catalog.py, figs.py, figs2.py, js/, style.css, build.py
```

## Run everything

Needs `clang`/`lld`/`llvm` 15+ with the RISC-V target, `iverilog` 12, `make`, `python3`, `node`,
`qemu-user` and `qemu-system-misc` 8+. Optional: Spike (co-simulation, vector reference), Yosys (synthesis),
Verilator 5 (the FPU and vector runs use it when present: about 40× faster than Icarus), Berkeley TestFloat,
riscv-vector-tests.

```sh
sudo apt install clang lld llvm iverilog make python3 nodejs qemu-user qemu-system-misc yosys
git clone --recursive https://github.com/riscv-software-src/riscv-tests.git ../riscv-tests
git clone https://github.com/eembc/coremark.git ../coremark

make hello                                   # C program on the Volume 1 cores
bash tests/run_mc_tests.sh ../riscv-tests    # reference core: 217 official tests incl. F, D, S/U and paging
bash tests/run_fpu_testfloat.sh ../berkeley-testfloat-3/build/Linux-x86_64-GCC/testfloat_gen   # FPU vs TestFloat
bash tests/gen_vector_tests.sh ../riscv-vector-tests ../spike-install   # build the 1,402 vector tests
bash tests/run_vector_tests.sh               # ... and run them on the core
bash tests/run_v_random.sh 200 400           # random vector programs in lock-step with Spike
bash tests/run_v_random.sh 60 200 vm ../riscv-tests   # same, user mode under Sv32 demand paging
bash tests/run_p5_tests.sh ../riscv-tests    # pipeline with traps, all four predictors
bash tests/run_kernel.sh                     # mini kernel: QEMU and RTL must print the same
python3 tests/act/make_config.py ../riscv-arch-test ../sail-riscv-Linux-x86_64/bin/sail_riscv_sim   # Sail + ACT4 config
python3 tests/act/run_arch_test.py ../arch-test-3 ../sail-riscv-Linux-x86_64/bin/sail_riscv_sim \
    ../riscv-arch-test/config/atlas/atlas-mc/sail.json build/vl_big/vsim   # compliance vs Sail
bash tests/run_riscv_dv.sh ../riscv-dv 5     # riscv-dv programs vs Spike (Python 3.12 env: see the script)
bash tests/run_mp_tests.sh ../riscv-tests 4 4 0    # riscv-tests on a 4-hart cluster with 64-byte L1s
bash tests/run_mp_random.sh 400 4 4 400 0          # random multi-hart programs, every access checked
bash tests/run_mp_programs.sh                      # SMP programs on 1, 2, 4 harts: RTL and qemu-system-riscv32 -smp N
bash tests/run_soc.sh sw/soc/dma.c 2 flash +stats   # one SoC program, booted from flash by the boot ROM
bash tests/run_soc_all.sh ../riscv-tests           # the whole SoC regression (build/soc_tests.txt)
bash tools/xls/prove_dslx_refs.sh                  # DSLX-to-RTL references proved equal to XLS output
(cd examples/above_rtl && python3 test_crc32.py)   # cocotb on XLS-generated RTL (Volume 25)
bash tests/run_soc.sh sw/soc/dbg.c 2 flash +jtag_test   # JTAG debugger model: halt, step, registers, SBA
bash tests/run_soc_openocd.sh                      # GDB -> OpenOCD -> JTAG -> the RTL (apt install openocd gdb-multiarch)
bash tests/run_soc_opensbi.sh 2                    # OpenSBI 1.5.1 + S-mode payload on 2 harts (needs ../ext/opensbi)
bash tests/run_soc_cosim.sh                        # the SoC against Spike, instruction by instruction
bash tests/run_lint.sh                             # Verilator -Wall, 0 warnings with lint/waivers.vlt
bash tools/synth/synth_soc.sh 1 4 16               # sv2v + Yosys: gates, flip-flops, no latches
bash tests/run_vol0.sh                             # Volume 0: lint + every block against its reference model
python3 tools/vol0/spice.py                        # Volume 0 device measurements (needs ngspice)
bash tests/run_soc_coremark.sh 1                   # CoreMark/MHz on the SoC, four memory configurations, with HPM counters
bash tests/run_xbar.sh                             # AXI4 crossbar: 5 seeds x 8,000 random transactions
bash tests/run_dsp.sh                              # Volume 7 RTL vs numpy/zlib + communication measurements
bash tests/run_acc.sh                              # Volume 8 systolic array vs numpy + quantisation study
python3 tools/analog/analog.py                     # Volume 9 ngspice + Python measurements
bash tests/run_serdes.sh                           # Volume 10 8b/10b and PRBS RTL, link simulation
bash tests/run_sec.sh                              # Volume 11 SHA-256, PMU, lock-step, SECDED RTL; CPA; UPF check
bash tests/run_pd.sh                               # Volume 12 SKY130 synthesis, STA, Tiny Tapeout gate-level, scan, ATPG
bash tests/run_eda.sh                              # Volume 13 EDA algorithms on repository netlists
bash tests/run_emb.sh                              # Volume 14 RTOS on QEMU and the RTL SoC, device tree
bash tests/run_emg.sh                              # Volume 15 emerging-hardware models
bash tests/run_prac.sh                             # Volume 16 cost models and quiz bank
bash tests/run_clkrst.sh                           # clock/reset unit, APB clock-domain bridge, CDC checker
bash tests/run_periph.sh                           # peripheral subsystem: class-based env, coverage, power-aware sim
bash tests/run_formal.sh                           # formal proofs (yosys-smtbmc + z3), mutants, equivalence
bash tests/run_mbist.sh                            # memory BIST fault-injection campaign
bash tests/run_power.sh                            # SKY130 power from gate-level activity, clock gating
bash tests/run_soclead.sh                          # SDC lint, SoC QoS model, metal-only ECO proof
bash tests/run_socgen_all.sh                       # SoC generator: 3 SoCs from 3 YAML files, decode proof, all views
python3 tools/socgen/socgen.py configs/socgen/atlas_meter.yaml   # generate one SoC -> build/socgen/atlas_meter/
bash tests/run_fpga_sim.sh sw/soc/hello.c          # the Arty A7 board top: flash boot at 4 MiB, UART at 115200 baud
cd fpga/arty_a7 && vivado -mode batch -source build.tcl   # bitstream + flash image (needs Vivado)
bash tests/run_all.sh ../riscv-tests ../coremark   # everything, including measurements (about an hour)

python3 book/build.py                        # rebuild the site; fails on any unchecked claim
```

## Verification status (from the last full run)

| Item | Result |
|---|---|
| Volume 0 blocks against reference models (adders, Booth, priority encoder, barrel shifter, SECDED, LFSR, FSM, arbiter, sync and async FIFO, Atlas-8) | 11 / 11, 1,946,700 checks; Verilator -Wall clean (15 modules) |
| Volume 0 device measurements (ngspice level 1): inverter VTC and noise margins, FO1/FO4, NAND2 vs NOR2, VDD scan, ring oscillator | reproduced by `tools/vol0/spice.py` |
| Volume 1 cores: rv32ui (single-cycle with `env/p` and bare, pipeline bare), rv32mi on single-cycle | 127 / 127 |
| Reference core: rv32ui, um, ua, uc, uf, ud, uzba, uzbb, uzbc, uzbs, uzicond, mi, si | 136 / 136 |
| Reference core: rv32ui/um/ua/uc/uf/ud in user mode under Sv32 paging (`env/v`) | 81 / 81 |
| FPU against Berkeley TestFloat (36 operations × 5 rounding modes, results and flags) | 4,195,568 vectors, 0 mismatches |
| Random F/D programs in lock-step with Spike | 50 / 50 (111,796 instructions) |
| Vector unit: riscv-vector-tests for Zve32f, VLEN 128 (516 instruction families) | 1,402 / 1,402 |
| Random vector programs vs Spike, incl. illegal encodings, whole VRF compared | 200 / 200 (4,367,352 instructions) |
| Same, in U mode under Sv32 demand paging (faults part-way through vector accesses) | 60 / 60 (21,671,714 instructions) |
| vfrec7 / vfrsqrt7 tables against SoftFloat | 2,000,000 inputs, 0 mismatches |
| p5 pipeline: rv32ui + rv32mi, each of 4 branch predictors | 188 / 188 |
| Mini kernel on RTL vs QEMU `virt` | identical output |
| Lock-step co-simulation against Spike on every riscv-tests program | 135 identical, 1 known legal difference (47,550 instructions) |
| riscv-arch-test 3.10.0 against the Sail golden model (I, M, A, C, F, D, B, Zicond, Zifencei, privilege) | 424 / 424 applicable, signatures identical (11 Zcb not applicable) |
| riscv-dv random programs (Python generator) in lock-step with Spike | 40 / 40 generated programs (72,432 instructions), 8 of 18 test types; the rest hit pygen defects (see Vol 4, riscv-dv chapter) |
| Multi-core cluster: riscv-tests on 2 harts (1 KiB L1), 4 harts (64 B L1), 4 harts (1 KiB L1, bus latency 6) | 217 / 217 each; 55 M reads checked against the golden memory |
| Multi-core: random multi-hart programs (loads, stores, 7 AMO types, LR/SC, fences on 16 shared lines) | 800 / 800 (2.9 M reads, 336 K atomic operations checked) |
| Multi-core: SMP programs on 1, 2 and 4 harts, RTL with all checkers and QEMU virt | 17 / 17 |
| SoC: riscv-tests on 2 harts (L1 1 KiB, L2 4 KiB) and 4 harts (L1 64 B, L2 256 B), store buffer 4, 8 checkers every clock, DRAM answering out of order | 217 / 217 each; 56.8 M reads checked |
| SoC non-blocking L2 vs the previous blocking home, 4-hart random programs (seeds 1-3) | 67.3-71.6 K → 20.0-22.3 K clocks (3.2-3.4x); up to 4 refills in flight; about 1,000 out-of-order beats per run |
| SoC: random multi-hart programs (4 harts tiny caches, 2 harts SB 8) | 450 / 450 (1.78 M reads, 185 K atomics checked) |
| SoC: programs booted from SPI flash by the boot ROM + hello, DMA, UART (interrupts, 16550 loopback), SPI NOR (erase/program/XIP, quad XIP 5,390 vs 8,385 clocks single), watchdog reset, GPIO, JTAG debug, SMP programs, 2 and 4 harts | 30 / 30 (incl. the performance-counter test) |
| AXI4 crossbar 2x2, random traffic, out-of-order interleaved responses, AXI checkers on all ports | 5 / 5 seeds, 40,000 transactions |
| Hardware performance counters (mhpmcounter3-6, 8 events): exact-count test on the SoC | 100/100/100/100 loads, stores, branches, atomics |
| Volume 7 RTL: 64-point FFT (40 frames vs numpy), CORDIC (all 65,536 phases), FIR (bit-exact), CRC-32 (vs zlib) | 4 / 4; FFT SQNR 58.7 dB, CORDIC max error 1.71 LSB |
| Volume 7 measurements: SQNR vs bits, BER of 4 modulations vs theory, Viterbi coding gain, OFDM with/without CP, FMCW radar, beamforming | pass |
| Volume 8: INT8 8x8 systolic array, 200 tiles bit-exact vs numpy; INT8 network accuracy equals FP32 within 0.3 % | pass |
| Volume 9: ngspice OTA, bandgap, LDO; SAR DNL/INL, sigma-delta SNR vs OSR, PLL lock | measured |
| Volume 10: 8b/10b encoder/decoder exhaustive both disparities, PRBS31 error counting; 56 Gb/s NRZ/PAM4 FFE/DFE link | 1,080 checks, 0 failures |
| Volume 11: SHA-256 RTL vs hashlib (259 messages), power sequencer vs UPF rules, lock-step fault injection (2,000), SECDED all single/double errors; AES key by CPA; UPF vs RTL | 156,461 checks, 0 failures |
| Volume 12: 13 blocks on SKY130 HD with STA; Tiny Tapeout Atlas-8 gate-level sim, scan chain, ATPG | 99.9 % stuck-at test coverage |
| Volume 13: Quine-McCluskey (300 functions), BDD equivalence of adder netlists, placement and routing | pass |
| Volume 14: preemptive RTOS on the RTL SoC and QEMU; device tree | pass |
| Volume 15: crossbar, MZI mesh, transmon DRAG, LIF neuron models | pass |
| Clock/reset unit and APB CDC bridge in real time, 3 clock ratios; structural CDC check (bridge clean, planted mistakes found) | 6,558 checks, 0 failures |
| Peripheral subsystem (timer/PWM, I2C + EEPROM, RTC across clocks and power-off, pin mux): class-based environment | 2,407 checks; functional coverage 100 %; code coverage 99.2 % |
| Formal: FIFO, arbiter, generated register block proved by k-induction; CDC bridge BMC; 4/4 mutants caught; adders equal | pass |
| Memory BIST: 7 fault classes x 200 injected faults | March C- 1,400 / 1,400 |
| Power on SKY130 from gate-level activity, with and without clock gating; metal-only ECO proved equivalent; SDC lint | pass |
| SoC generator: reference + microcontroller + smart-meter SoCs generated from YAML, each booted and running its programs; generated decode = hand-written for all 2^32 addresses (SAT); 5 invalid configs rejected | see build/socgen_tests.txt |
| CoreMark on the SoC (1 hart, RV32IMA, checksums validated), 4 memory configurations, stalls split by HPM counters | 0.696 CoreMark/MHz (L1 1 KiB, L2 4 KiB, DRAM 20 clocks) down to 0.477 (L2 = L1 size) |
| SoC lock-step against Spike: every riscv-tests program, every instruction (1 hart) | 216 / 216 (1.79 M instructions) |
| Arty A7 board top in simulation: MMCM, BRAM memory, QSPI flash boot at 4 MiB through STARTUPE2, UART 115200 baud | pass (375,779 clocks) |
| GDB -> OpenOCD 0.12 -> JTAG -> PULP riscv-dbg -> hart: software/hardware breakpoints, watchpoint, stepi, memory | pass |
| OpenSBI 1.5.1 on 2 harts + S-mode payload (BASE, DBCN, TIME, IPI, HSM, SRST) | pass (47.5 M clocks) |
| Verilator -Wall lint (reviewed waivers) / sv2v + Yosys synthesis | 0 warnings / 0 latches, 0 check problems, 469 K gates, 15.5 K flip-flops (1 hart) |
| SoC litmus: store buffering (SB) relaxed outcome | 188 / 400 (2 harts), 196 / 400 (4 harts); 0 with fences; MP and LB never relaxed (TSO) |
| Not run here | Vivado implementation and timing, the board itself, Xilinx-mapped utilisation (Yosys `synth_xilinx` exceeds 8 GB), Linux (needs DDR3 via MIG); `ma_data` (cores trap on misaligned access, allowed by the spec), `breakpoint` (no Sdtrig) |

## Licence

- Book text, figures and generated pages (`book/`, `index.html`, `vol*.html`): [CC BY-SA 4.0](LICENSE-TEXT.md). Credit "Silicon Atlas by Shashank Nadig M"; share adaptations under the same licence.
- RTL, testbenches, software, scripts and tools: [Apache License 2.0](LICENSE).
- Vendored third-party IP keeps its own licence (`ip/pulp`: Solderpad 0.51; see `ip/README.md`).
