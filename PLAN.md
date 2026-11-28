# Silicon Atlas — build plan and status

Name: **Silicon Atlas** (was "RISC-V Zero to Mastery"). Tagline: the executable RISC-V book,
from the first bit to an out-of-order core. Name lives in book/build.py (BOOK_NAME).

Site = index.html (catalogue: searchable map of every topic, depth, evidence) + vol1..vol4.html.

## Volumes
- Vol 1 Foundations (done): numbers, RV32I, ABI, toolchain, single-cycle, 5-stage, M-mode traps, verification.
- Vol 2 The Extensions: landscape/profiles, M, A+RVWMO, C, B (Zba/Zbb/Zbc/Zbs), Zicond/Zifencei/Zicntr/Zihpm/CMO/hints,
  F/D/Zfh/Zfa/Zfinx, V, RV64I, scalar+vector crypto, CFI, other recent extensions.
- Vol 3 Privileged: modes/SEE, CSRs, delegation, S-mode traps, interrupts (CLINT/ACLINT/PLIC/AIA), Sv32/39/48/57,
  PMP/ePMP/PMA, boot + SBI/OpenSBI, mini-kernel on RTL+QEMU, H extension, debug/trace, misc Sm*/Ss*.
- Vol 4 Microarchitecture: multi-cycle (mc core), pipeline variants + precise traps, branch prediction, caches/TLB,
  superscalar, out-of-order (renaming/ROB/LSQ), real cores tour, PPA (synthesis), verification at scale;
  Part V: riscv-arch-test vs Sail, riscv-dv, verification toolbox (fresher to sign-off), RISC-V today (RVA23, frontier).

## RTL
- rtl/ (Vol 1): single-cycle, 5-stage.
- rtl/mc/: multi-cycle RV32IMAFDC_Zicsr_Zifencei_Zba_Zbb_Zbc_Zbs_Zicond_Zve32f_Zvl128b, M/S/U, Sv32 (walk per access,
  Svade), 16 PMP. States FETCH ACCESS WALK EXEC DIV AMOW FPU VEC.
  tests/run_mc_tests.sh: rv32ui 41, um 8, ua 10, uc 1, uf 11, ud 10, zba 3, zbb 18, zbc 3, zbs 8, zicond 2, mi 15, si 6,
  v-rv32ui/um/ua/uc/uf/ud (paging): 217 in all.
- rtl/fpu/: IEEE 754 single+double. fpu_unpack (NaN-box, classify, normalise), one FMA path (W=116 window, jamming
  shift) for add/sub/mul/fma, restoring div (59 bits) + digit-by-digit sqrt (57), conversions, one rounder (fpu_round,
  tininess after rounding). Verified: tests/run_fpu_testfloat.sh (Berkeley TestFloat, RISCV specialisation, -exact for
  f->int), rv32uf/ud (p and v), tests/run_fp_random.sh (random F/D vs Spike).
- rtl/vec/: Zve32f, VLEN=128, element-serial (mc_vec.sv), shares the FPU, loads/stores one element at a time through
  the core's ACCESS (translation, PMP, precise vstart, fault-only-first). vec_est7.sv = vfrec7/vfrsqrt7 tables
  (checked vs softfloat on 2M inputs). Verified: riscv-vector-tests (tests/gen_vector_tests.sh + run_vector_tests.sh,
  Spike as rv32imafdc_zve32f_zvl128b: plain 'v' would mean ELEN=64), tests/run_v_random.sh (random incl. illegal
  encodings via tools/vasm_fix.py, VRF folded into x regs, cosim vs Spike), same in U mode under Sv32 demand paging
  (env/v with illegal/misaligned delegated to its S-mode handler).
- Verilator (5.x) is used by the FPU/vector runners when present (~40x faster than Icarus); Icarus otherwise.
  Skipped: ma_data (traps on misaligned, allowed), breakpoint (no Sdtrig).
- Vol 5 Multi-core: why multi-core, consistency in hardware (litmus measured), coherence protocols, industry
  interconnects (TileLink, ACE, CHI, Andes CM, P-Mesh, Culsans, XiangShan), locks/barriers, IPIs/SBI, the cluster,
  its verification, performance.
- rtl/mp/: N harts (mc_core HARTID), MESI L1 per hart (unified, direct-mapped, 16 B lines, write-back), atomic
  snooping bus with round-robin arbiter, AMO bus lock, run-time latency. Core gained mem_lock, mem_atomic,
  resv_valid_o/resv_addr_o, resv_kill. Bugs found and fixed: access must complete in its own bus transaction
  (store ping-pong livelock); reads wait on an invalidating snoop of their line (LR on stale copy -> lost update);
  read pinning while a reservation is held (LR/SC livelock with tiny caches).
  tb/tb_mp.sv checkers: golden memory, one writer per line per clock, SWMR, data value, atomicity (LR/SC, AMO).
  Runners: run_mp_tests.sh (riscv-tests incl. env/v coherence_torture), run_mp_random.sh (tools/mp_random.py),
  run_mp_programs.sh (sw/mp on RTL + QEMU virt -smp N).
- Vol 6 The SoC (rtl/soc): per-hart store buffer (TSO; lazy drain with age limit; FENCE/SYSTEM/atomics/IO drain;
  core gained mem_fence/fence_ready and mem_boff), shared inclusive direct-mapped L2 with full-bit-vector directory,
  back-invalidation, L2 pin for reserved lines (no-allocate read, b_noalloc to L1), non-blocking home (MSHR per requester, set ownership, AXI ARID per requester, out-of-order and interleaved
  responses, 4-line write-back buffer with forwarding), AXI4 4-beat bursts to DRAM, AXI4-Lite device path, coherent DMA port;
  AXI-Lite->APB bridge (2 masters); APB: boot ROM 0x1000, test 0x100000, CLINT, PLIC (QEMU virt layout, ctx 2h/2h+1),
  UART 16550 subset, GPIO (edge irq, straps), DMA engine, flash 0x2000_0000. Boot ROM: strap, flash header,
  DMA copy, PLIC claim, checksum, IPIs. tb_soc: 8 checkers. Runners: run_soc.sh, run_soc_all.sh.
- Vol 6 Part V: JTAG debug (PULP riscv-dbg vendored in ip/pulp; core debug mode, dcsr/dpc/DRET, 2 Sdtrig mcontrol
  triggers; soc_sba coherent system bus access; ndmreset), 16550 UART with serial pins, SPI NOR controller with XIP
  (W25Q model), two-stage watchdog, AXI/APB protocol checkers, Spike lock-step of the SoC, OpenOCD+GDB session,
  OpenSBI 1.5.1 boot (gen_dts.py), Verilator -Wall lint clean, sv2v+Yosys synthesis.
- Vol 6 round 3: non-blocking L2 + write-back buffer (3.4x on 4-hart random programs), AXI IDs, out-of-order
  interleaving DRAM model and ID-aware checker; quad SPI (6B, QE); Arty A7 board top (MMCM, STARTUPE2 QSPI,
  BRAM memory, XIP_OFFSET 4 MiB, JTAG on Pmod JA), XDC, Vivado build.tcl, board-top simulation at 115200 baud.
- Round 4: Volume 0 (17 chapters, tested RTL, ngspice and Yosys measurements), per-chapter prerequisites with an
  ordering check, reading paths, 31 new figures (Volume 0 and Volumes 4-6), NoC/chiplet chapter, CoreMark on the SoC, CI.
- Round 5: renamed Silicon Atlas; licences; Volume 7 (DSP and comms) and Volume 8 (accelerators) with tested RTL;
  AXI crossbar; HPM counters; planned Volumes 9-16.
- Roadmap: 9 analog/mixed-signal/clocks; 10 high-speed interfaces; 11 low power, security, safety; 12 physical design,
  DFT and a real tape-out (RTL to GDSII on SKY130); 13 inside the EDA tools; 14 embedded software and Linux;
  15 emerging hardware; 16 engineering practice and case-study SoCs; plus glossary, cheat sheets, quiz bank.
- Release 9 (2026-11-24): Volumes 9-16 written and tested (runners tests/run_{serdes,sec,pd,eda,emb,emg,prac}.sh).
  Next phase: Linux. Order: buildroot rv32 on QEMU virt; same kernel on the SoC model with a larger DRAM model;
  FPGA with DDR3; platform drivers for atlas,gpio / atlas,dma / atlas,wdt. Tiny Tapeout submission is the author's step.
- RTL still to do: non-blocking L1 (MSHRs), crossbar integrated in the SoC with two DRAM channels, RV64 + Sv39,
  an out-of-order core in RTL.
- Next (needs hardware or a bigger machine): Vivado implementation and the board itself; DDR3 through Xilinx MIG
  (>= 32 MiB) and a Linux boot; caches in block RAM (registered reads) for a 2-hart FPGA build.
- Compliance: tests/act/run_arch_test.py, riscv-arch-test 3.10.0 vs Sail 0.16 (config from tests/act/make_config.py,
  which also writes the ACT4 config). Sail validation forced RTL alignment: pmpcfg R0W1 cleared, reserved xtvec mode
  ignored, menvcfg/senvcfg.FIOM added. pmp32 skipped (does not assemble in 3.10.0). ACT4 needs the UDB Ruby gem.
- Random: tests/run_riscv_dv.sh, riscv-dv pygen through tests/dv_gen.py (in-process: pygen's sys.exit in a Pool worker
  hangs Pool.map). --num_of_sub_program=0 (pygen has no callstack_gen). Spike with the core's full ISA.
- Theme: book/style.css "navy & champagne" (after VLSID 2027): navy chrome with grid and glows, glass HUD cards with
  gold corner brackets, gold gradient accents, pill kickers + diamond dividers; Lato / Plus Jakarta Sans / JetBrains Mono.

## Verification hooks in build
- <asm> assembled by llvm-mc; <asm run> executed in rv.js; <asm qemu ...> executed on qemu-user via tools/qrun.py.

## Roadmap after release 10: from "explained" to "you could build the company" (2026-11-24)

Test for every item: a reader can (1) explain it, (2) build it, (3) prove it works, and (4) price and ship it.
Volumes 7-16 already cover most topics at levels 1 and 2, with small RTL kernels. The gaps are level 3/4 depth
(a real subsystem, in the SoC, verified, measured) and the company layer.
Legend: **P** = buildable and measurable with open tools here · **T** = theory, models and numbers only (needs a
foundry, lab or licensed IP).

### Wave 1: done next (closes what is open)
| # | Item | P/T | Evidence of done |
|---|---|---|---|
| 1.1 | Peripheral subsystem in soc_top | P | **done 2026-11-24**: SoC programs incl. periph.c pass on 2 and 4 harts; lint, SDC, UPF, DTS updated |
| 1.2 | Linux to a BusyBox shell (RTL model + Arty A7) | P | boot log; driver for each atlas,* device-tree node |
| 1.3 | Same scripts for Cadence/Synopsys (Xcelium, Genus, Innovus, Tempus, Voltus, JasperGold, Conformal) | P (licensed) | open vs commercial QoR table on the same blocks |
| 1.4 | Real UVM library (Verilator ≥ 5.028 or Xcelium): covergroups, constraints, RAL | P | periph env on the UVM library; coverage from covergroups |
| 1.5 | Unbounded formal for the CDC bridge; coherence protocol model-checked | P | k-induction proof; TLA+/SMT model of MESI + directory |
| 1.6 | Reproducible toolchain (Docker/Nix), pinned versions | P | `make all` gives the same numbers on any machine |

### Wave 2: SoC generator and IP product (InCore, Arm CSS, SiFive)
| # | Item | P/T | Evidence |
|---|---|---|---|
| 2.1 | One YAML → whole SoC: RTL top, memory map, interconnect, PLIC wiring, C headers, device tree, linker script, docs, tests | P | **done 2026-11-27**: tools/socgen; 3 SoCs booted; reference top generated and checked in |
| 2.2 | Core/subsystem configurator (caches, harts, extensions) with PPA table per configuration | P | **partly done**: harts/caches/devices configurable, block-level SKY130 area/fmax per config; extensions and CoreMark per config open |
| 2.3 | IP deliverable kit: IP-XACT, integration guide, lint/CDC/SDC reports, release notes, versioning | P | a release tarball that passes an "IP intake" checklist |
| 2.4 | Compliance and platform: RVA23 profile gaps, ACT, SBI/UEFI/ACPI basics, Arm BSA/SBSA as comparison | T+P | profile checklist; ACT run |

### Wave 3: data-centre and AI silicon (NVIDIA, AMD, Broadcom XPU, Astera Labs)
| # | Item | P/T | Evidence |
|---|---|---|---|
| 3.1 | SIMT GPU core: warps, scheduler, divergence/reconvergence stack, banked RF, shared memory, coalescer; kernels in a mini CUDA-like language | P | SAXPY/GEMM/reduction kernels; IPC and bank-conflict counts vs model |
| 3.2 | Tensor unit: BF16/FP8/MX formats, 2:4 sparsity, on SoC with DMA; tiled GEMM compiler | P | GEMM = numpy bit-exact; roofline point measured |
| 3.3 | Transformer inference on the SoC: KV cache, memory-bound decode | P | tokens/s vs roofline prediction |
| 3.4 | DDR controller: bank FSMs, FR-FCFS, refresh, JEDEC timing; PHY behavioural model; training theory; HBM pseudo-channels (T) | P+T | DDR3/4 vendor memory model passes; bandwidth efficiency vs pattern |
| 3.5 | PCIe: LTSSM, data link layer (ACK/NAK, replay, LCRC), transaction layer (TLPs, credits, ordering); PIPE PHY model | P | two endpoints link up and exchange TLPs under injected errors |
| 3.6 | CXL.mem type-3 device (Astera Leo-style) and memory pooling | P+T | host-managed memory reads/writes through CXL.mem flits |
| 3.7 | UCIe die-to-die adapter (FDI/RDI, CRC, retry) and a 2-die SoC | P | two-die simulation; latency and bandwidth per lane |
| 3.8 | Retimer/SerDes: CDR, CTLE/DFE adaptation, eye margining (Astera Aries) | T (models) | eye/BER vs channel loss; adaptation converges |
| 3.9 | Switch ASIC (Broadcom Tomahawk, Astera Scorpio): VOQ, iSLIP, shared buffer, cut-through, ECMP, PFC/ECN | P | throughput/latency curves vs load; no head-of-line blocking |
| 3.10 | Large NoC: mesh routers, virtual channels, deadlock-freedom proof; CHI-like coherent mesh (Arm CMN) | P | 4x4 mesh; formal deadlock proof; traffic latency curves |
| 3.11 | Cycle-accurate performance model correlated with RTL | P | error % per benchmark; design-space sweep |
| 3.12 | Emulation and FPGA prototyping at scale: partitioning, multi-FPGA, transactors | T+P | SoC on Arty + a host transactor |
| 3.13 | Rack view: power delivery, cooling, telemetry, fleet RAS (Astera COSMOS-style link telemetry) | T | per-link health dashboard from simulated counters |

### Wave 4: mobile, edge and camera SoCs (Qualcomm, Samsung Exynos, BigEndian)
| # | Item | P/T | Evidence |
|---|---|---|---|
| 4.1 | Camera pipeline: MIPI CSI-2 receiver (D-PHY T), ISP (black level, debayer, AWB, CCM, gamma, NR, scaler) | P | PSNR vs Python golden on real raw images |
| 4.2 | Video encoder blocks (H.264/H.265): motion search, transform, CABAC/CAVLC | P (blocks) | bit-exact vs reference encoder per block |
| 4.3 | Vision NPU on the SoC: int8 CNN end to end (camera → NPU → result) | P | detections/s and mW per frame |
| 4.4 | DSP core (VLIW, Hexagon/AI-Engine style): scratchpads, DMA, dataflow tiles | P | FIR/FFT kernels: cycles vs theory |
| 4.5 | Everyday IP built and integrated: USB 2.0 device, 1G Ethernet MAC (RGMII), SD/eMMC host, I3C, CAN-FD, QSPI/OSPI | P | each with a vendor-model testbench and a driver |
| 4.6 | DVFS: clock generator + PLL model, voltage/frequency table, governor; AVS with ring-oscillator sensors | P+T | energy per task across operating points |
| 4.7 | Silicon lifecycle: PVT sensors, path-delay monitors, aging, field telemetry | P+T | sensor RTL + calibration model |
| 4.8 | Security product: OpenTitan-style root of trust, OTP/eFuse controller, key ladder, signed boot chain, secure debug unlock, TRNG health tests, PQC note | P | tampered image refused; debug locked without the token |
| 4.9 | Modem digital front end: NCO/DDC, CIC + FIR decimation, OFDM receiver chain, LDPC/polar decoding (T) | P | EVM/BER curves on the RTL chain |

### Wave 5: FPGAs and EDA (AMD/Xilinx, Altera, OpenFPGA)
| # | Item | P/T | Evidence |
|---|---|---|---|
| 5.1 | Build an FPGA fabric: LUT/CLB, routing, BRAM, DSP; OpenFPGA + VPR; bitstream | P | benchmarks placed, routed and simulated on the generated fabric |
| 5.2 | Partial reconfiguration, configuration security (bitstream encryption) | T+P | |
| 5.3 | HLS flow (Bambu/Dynamatic) vs hand RTL | P | QoR comparison |
| 5.4 | EDA tool depth: incremental STA with SI/OCV, legaliser, global router, CTS | P | |

### Wave 6: silicon operations (Samsung foundry/memory, OSATs, startups)
| # | Item | P/T | Evidence |
|---|---|---|---|
| 6.1 | First real tape-out: Tiny Tapeout / SKY130 shuttle; bring-up board; measured fmax, power, errata | P | silicon measurements in the book |
| 6.2 | Sign-off depth: multi-corner multi-mode, OCV/POCV, extraction, IR/EM, SI, DRC/LVS on SKY130 | P | MCMM report; IR-drop map |
| 6.3 | SRAM macros (OpenRAM on SKY130) in place of flop arrays | P | area/power vs flop RAM |
| 6.4 | Analog for digital leads: PLL, LDO, POR, IO and ESD, as integration items with specs | T+P | spec sheet + behavioural model per block |
| 6.5 | Packaging: wire bond vs flip chip, substrates, 2.5D/3D, SI/PI, thermal; known-good-die test | T | thermal and cost calculator |
| 6.6 | Production test: ATE program, test time and cost, binning, burn-in, SLT, yield learning, RMA | T+P | test-cost model; bin map from simulated wafers |
| 6.7 | Memory technology: DRAM/HBM/NAND cells and stacking (Samsung, Micron, SK hynix) | T | |

### Wave 7: building the company (startup → product company)
| # | Item | Evidence |
|---|---|---|
| 7.1 | Product definition: market sizing, customer interviews, PRD → spec → test traceability | a PRD template filled for one case study |
| 7.2 | Business model: build vs buy IP, licence vs royalty, BOM, ASP, gross margin, NRE, break-even volume | spreadsheet model |
| 7.3 | India: ISM / DLI incentives, SCL and foundry access, OSAT/ATMP (Tata, Micron), MPW options, export controls | sourced, dated tables |
| 7.4 | Team and gates: org per phase, hiring plan, design reviews (arch, RTL freeze, DV sign-off, tape-out), risk register | checklists per gate |
| 7.5 | EDA, IP and compute budget; tool licensing models | cost table per team size |
| 7.6 | Customer side: datasheet, SDK, eval board, FAE support, errata and PCN process, longevity | a datasheet for the SoC in this book |
| 7.7 | Legal: NDAs, IP licences, patents and freedom to operate, open-source licence compliance | checklist |

### Capstone case studies (all volumes applied to one product, technology + business)
| Product | Company type | Uses |
|---|---|---|
| Smart-meter SoC for India (metrology AFE, DSP, DLMS, security, 10-year RTC battery) | product startup | waves 4, 6, 7 |
| Surveillance camera SoC (ISP, encoder, NPU, secure boot) | fabless startup (BigEndian-type) | waves 4, 6, 7 |
| PCIe/CXL retimer and switch | connectivity company (Astera-type) | wave 3 |
| AI inference chiplet with HBM and UCIe | XPU (Broadcom/NVIDIA-type) | wave 3 |
| RISC-V SoC generator business | IP company (InCore/Arm-type) | wave 2 |
| FPGA with AI-engine tiles | FPGA vendor (AMD/Altera-type) | wave 5 |
