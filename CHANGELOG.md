# Changelog

Every release lists what changed in the book and in the RTL, and which regressions were re-run on the final RTL.
Errata (mistakes found after a release) are listed with the release that fixes them.

## 2026-12-28 · release 21: Linux on the SoC, RTL quality and tape-out, AI in EDA, the business, certificates

- **Volume 31, Linux on a RISC-V SoC (8 chapters).** OpenSBI 1.5.1 and Linux 6.12 (rv32_defconfig) built and booted
  on QEMU's RV32 virt machine to a user-space init written with the kernel's nolibc; the boot log is read line by line.
  The SoC's device tree (now with the watchdog's clock-frequency) compiles with dtc. GPIO (gpiolib with a rising-edge
  irq_chip) and two-stage watchdog (watchdog core) drivers for this SoC compile as modules with W=1 and no warnings.
  Plus kernel configuration and Buildroot, early-boot debugging, the AIA (APLIC, IMSIC), the RISC-V IOMMU, and
  Zephyr and FreeRTOS ports. Everything is reproducible with `examples/linux/build_and_boot.sh`.
- **Volume 32, RTL Quality and Tape-out (7 chapters):** coding guidelines, lint with a real Verilator 5.020 run on six
  classic mistakes (`examples/lint/`), CDC and RDC as a sign-off flow, design reviews and checklists, version control
  and CI for hardware, the tape-out checklist, ECOs, spare cells and steppings.
- **Volume 13 gains AI in EDA (2 chapters):** ML prediction and flow-parameter search, the reinforcement-learning
  placement debate with both sides cited, LLMs for RTL and verification with rules for teams.
- **Volume 16 gains Running a chip business (4 chapters):** business models, product definition and datasheets, a unit
  cost, NRE and price model (`examples/business/chipcost.py`), funding a start-up with India's DLI scheme and Semicon 2.0.
- **Certificates:** every route on `/tracks` has *Get the certificate*: at 80% of the route's lessons read and 80% of its
  problems proved (from the synced progress), a certificate with a public verification link (`/cert?id=...`), printable
  as a PDF and shareable on LinkedIn.
- **Was this chapter clear?** buttons at the end of every chapter; the owner's dashboard gains a **Chapters** card:
  most read, most "not clear", drop-off inside chapters, open reports per chapter.
- **Leaderboard** (`/board`), opt-in: name, designation, problems proved, lessons read and current streak.
- **Fix:** reading progress was not recorded on the live site, whose addresses have no `.html` (`/vol12`); it is now.
- **Counts:** 33 volumes, 396 chapters, 1,908 lessons, 2,871 problems, 935 interview questions with 1,851 follow-ups.
  API tests: 70 passed (new: ratings, certificates, leaderboard, chapter view). Workbench tests: 54 passed.
- **One-time step:** run the three-table SQL from DEPLOY.md ("Release 21").

## 2026-12-28 · releases 18, 19 and 20: five new volumes, current standards, AI hardware, report a mistake, backups

- **Release 18.** Volume 10 gains *Memory interfaces now* (HBM3E, HBM4 / JESD270-4, LPDDR6 / JESD209-6, with sizing and
  controller consequences) and *Links now* (PCIe 7.0, CXL 4.0 with bundled ports, UCIe 2.0 and 3.0, IEEE 802.3dj-2026
  1.6T Ethernet). New **Volume 26, From Emulation to Production** (8 chapters): emulation, FPGA prototyping, software before
  silicon, the bring-up lab, silicon debug, characterisation, qualification (JEDEC test methods, AEC-Q100), yield ramp and
  production test. New **Volume 27, PDKs, Libraries and Memory IP** (6 chapters): the PDK, standard-cell libraries,
  characterisation and Liberty, SRAM and memory compilers, I/O and analog IP, choosing, buying and integrating IP.
  **Report a mistake** at the end of every chapter: signed-in readers' reports go to a new card on `/admin` (open, fixed,
  declined); without an account it opens a prefilled GitHub issue. **Weekly encrypted backups** of the reader database
  (`.github/workflows/d1-backup.yml`, AES-256 with your passphrase, kept 90 days) with a restore procedure in DEPLOY.md.
- **Release 19.** New **Volume 28, Architecture, Performance Modelling and NoCs** (11 chapters): how architects decide,
  workload characterisation, analytic models (Amdahl, Little, M/M/1, roofline), gem5 and SystemC/TLM, a trace-driven cache
  model, design-space exploration, specifications, performance validation, NoC topologies, routers and flow control,
  deadlock and QoS. Runnable models in `examples/perf/`.
- **Release 20.** Volume 8 gains *AI hardware now* (4 chapters): LLM inference (prefill, decode, KV cache, a throughput
  model), FP8, microscaling and FP4 (measured), attention in hardware, scale-up and scale-out fabrics (NVLink, UALink,
  Ultra Ethernet, collectives); examples in `examples/ai/`. New **Volume 29, Power, Package and Integrity** (8 chapters)
  and **Volume 30, Functional Safety** (8 chapters).
- **Proving Ground:** 11 new designs (`book/lab_problems7.py`): XY routing, a token-bucket regulator, a wormhole output lock,
  a Little's-law occupancy accumulator, a performance counter with overflow, a TMR voter, a windowed watchdog, a fault
  collection unit, a sticky error log, FP4 E2M1 rounding and an MX shared exponent; 142 Debug problems from proven
  mutants. Validation: 215 of 215 references pass, 215 of 215 starters fail.
- **Interview Room:** 42 questions on the new material.
- **Routes:** the architecture, SoC, protocols, physical design, low-power and safety, accelerators and leadership routes
  include the new chapters and problems.
- **Counts:** 31 volumes, 375 chapters, 1,842 lessons in 17 domains, 2,871 graded problems, 915 interview questions with
  1,825 follow-ups. API tests: 48 passed (new: reports). Workbench tests: 54 passed.
- **One-time step:** run the `reports` table SQL from DEPLOY.md ("Release 20") in the D1 console.

## 2026-12-24 · release 17: above RTL (HLS, XLS, generators), cocotb, an FSM viewer

- **Volume 25, Above RTL: HLS and Hardware Generators (12 chapters and sources).** Why design above RTL; scheduling,
  binding, pipelining and the initiation interval; C++ HLS in industry (Vitis HLS, Catapult, Stratus, directives,
  co-simulation); Google XLS and DSLX (the tools, the language, procs and channels) with a CRC-32 worked from DSLX to
  gates; Chisel, FIRRTL and CIRCT; SpinalHDL, Amaranth, Migen, MyHDL, PipelineC, Bluespec and Clash; verifying
  generated RTL (cocotb, XLS IR equivalence, Yosys miters, LEC); choosing between RTL, HLS and a generator; and a
  laptop lab for Windows and Linux (VS Code, OSS CAD Suite, RTL Studio, VaporView, WSL, XLS) with every command written out.
  Every DSLX listing was run on XLS v0.0.0-11580-ga4435354f; the examples are in `examples/above_rtl/`
  (DSLX sources, the generated Verilog, `run_xls.sh`, cocotb tests that pass on Icarus, a Makefile, and the same
  counter in Amaranth, Chisel and SpinalHDL).
- **Volume 17: a cocotb chapter** (Part VI, Python-based verification): how cocotb attaches to a simulator,
  triggers, drivers, monitors and scoreboards in Python, pyuvm and cocotbext-axi, the Makefile flow and the Python
  runner, cocotb 2.0 changes, VUnit, and when to use cocotb, VUnit or UVM. The sources list moved to its own file.
- **Workbench, 17 tools.** New **FSM viewer**: Yosys finds the state machines (`fsm_detect`, `fsm_extract`), the page
  draws the state diagram and the transition table, names states from `localparam` and `enum` declarations, takes a
  synchronous reset out of the graph, and flags unreachable states, dead ends, declared-but-unused states and unused
  encodings; registers that drive a port are included. **Schematic**: the RTL view keeps the hierarchy (breadcrumbs,
  double-click a block to open it) and clicking any cell selects its source lines in the editor. Two new examples.
- **Proving Ground: 11 DSLX-to-RTL problems** (`book/lab_problems6.py`, new HLS area): population count, saturating add,
  count leading zeros, absolute difference, Gray decode, bit reverse, maximum of three, parity, an enum ALU, CRC-8 and
  luma from a struct. Each reference is proved equal to the Verilog XLS generated from the DSLX shown
  (`tools/xls/prove_dslx_refs.sh`, 11 of 11 proved); 68 Debug problems from proven mutants.
- **Interview Room:** 25 questions in a new area, HLS and generators.
- **Chapter sources:** `@include path` puts a repository file in a chapter, and a bare `@id` now links to that chapter
  with its title (Volumes 20 to 24 gain those links too).
- **Counts:** 26 volumes, 328 chapters, 1,684 lessons in 15 domains, 2,718 graded problems, 873 interview questions
  with 1,766 follow-ups.

## 2026-12-23 · release 16: five new volumes, sign-in, real layouts, a new emblem

- **Four new volumes, 78 chapters and 4 source lists, 484 lessons.** Volume 20, Design for Test (20 chapters, from test economics and
  fault models through scan, ATPG algorithms, at-speed test, compression, test points, memory and logic BIST, JTAG and
  IJTAG, diagnosis, in-system test, tester patterns, chiplet and analog test, hierarchical DFT and secure test access).
  Volume 21, Physical Implementation (18 chapters: floorplan, power grid, placement, CTS, routing, closure,
  physical verification, hierarchy, low power, sign-off, extraction, advanced nodes, the flow, macros, I/O and package,
  reliability, DFM, 2.5D/3D). Volume 22, Analog and Mixed-Signal Design (21 chapters: gm/ID, noise, stability,
  matching, converter specs, SAR, sigma-delta, pipeline and interleaved ADCs, PLLs, real-number models, calibration,
  sensors, analog IP integration, switched capacitors, references and LDOs, DACs, oscillators, SerDes front ends,
  ESD, bias, filters). Volume 23, Formal Verification and Protocol Compliance (19 chapters: model checking, properties,
  convergence, equivalence, formal apps, CDC/RDC, formal sign-off, VIP and certification, AXI rules, coherence,
  datapaths, security, serial compliance, worked arbiter and FIFO proofs, liveness, CHI, SoC formal, open-source formal,
  bug patterns). Every chapter has a "Before you read" line and Check-yourself questions.
  Chapter sources are written in a compact format (`book/src/volNN/*.atlas`) and converted by `tools/content/dsl2html.py`.
- **Volume 24, Hardware Security and Cryptography (12 chapters, 76 lessons):** security goals and strength, SHA-256 and SHA-512 in hardware, HMAC, key derivation and authenticated encryption, AES-128 and AES-256 (round, S-box, key expansion, architectures, modes), RSA and elliptic curves (Montgomery, CRT), TRNG and DRBG with health tests, OTP, fuses, PUFs and key hierarchies, secure boot end to end (ROM steps, manifest, anti-rollback, revocation, measured boot, failure paths, glitch defence), post-quantum cryptography (FIPS 203/204/205, LMS/XMSS, draft FIPS 206, sizes, NTT and Keccak hardware, CNSA 2.0, migration), side channels in crypto hardware, the crypto subsystem of an SoC, and certification. 22 new Proving Ground designs (`book/lab_problems5.py`: SHA-2 functions, schedule and round, GF(2^8) arithmetic, MixColumns, ShiftRows, the S-box, AES-128 key expansion, GCM counter, constant-time tag compare, OTP word, lifecycle, anti-rollback, key revocation, glitch-resistant check codes, a repetition count test, an NTT butterfly, Keccak chi) and 418 Debug problems from proven mutants; 33 new interview questions.
- **Counts:** 1,605 lessons in 14 domains, 2,639 graded problems, 848 interview questions with 1,716 follow-ups.
- **Proving Ground:** 38 new reference designs (`book/lab_problems4.py`): scan registers, MISR, PRPG with phase
  shifter, an OCC pulse gate, March address generation, MBIST fail capture, the JTAG TAP, a JTAG data register, an IJTAG
  SIB, X-masking compaction, a linear decompressor, spare-row repair, fuse loading, flush checking, an LBIST controller;
  SAR logic, a sigma-delta modulator, bubble-corrected thermometer decoding, DWA, a lock detector, a frequency counter,
  hysteresis, segmented DAC decoding, chopping; power-gating and DVFS sequencers; a compliant VALID/READY source, AXI
  burst legality, WLAST, response merging, PRBS7, an exclusive monitor, link credits, a four-phase handshake; SECDED
  encode and decode. 575 new Debug problems from proven mutants. Validation: 193 of 193 references pass, 193 of 193
  starters fail (build/lab_validation.txt).
- **Interview Room:** 227 new questions (`book/interviews_src/*.txt`, converted by `tools/content/iv2py.py`): a new
  DFT area plus physical implementation, analog and mixed-signal, formal and protocol compliance.
- **Google sign-in, compulsory once configured, and a readers dashboard.** With the DEPLOY.md settings in place every
  page needs sign-in: *Continue with Google*, then one screen (name pre-filled, optional designation, consent tick).
  Stored: Google id, verified e-mail, name, picture, optional designation, consent time and active days; never
  passwords or Google tokens (`/privacy` lists it all). The owner's dashboard (`/admin`, e-mails in `ADMIN_EMAILS`)
  shows readers, new sign-ups, active today / 7 / 30 days, designations and the reader list with CSV download.
  Progress syncs across devices; Delete account erases everything. Cloudflare Pages Functions in `functions/`
  (the gate is `functions/_middleware.js`), shared code in `server/`, the D1 schema in `db/schema.sql`. Without
  the settings the site stays open exactly as before; `REQUIRE_SIGNIN=0` reopens it while keeping sign-in.
- **Place & route (SKY130): the Workbench's 16th tool.** A signed-in reader sends a small design; a GitHub Actions
  runner (`.github/workflows/gds.yml`, `tools/gds/run_job.py`) runs OpenROAD-flow-scripts on SKY130 HD and returns a
  layout picture, GDS, DEF, netlist and timing, area, power and DRC reports. 5 a day per reader, one at a time.
- **Tests:** `tools/api/run.sh` runs the whole back end against a local Pages emulator and a fake Google and GitHub:
  39 passed, 0 failed (the gate, sign-in with PKCE, refusal of wrong state, nonce, audience and unverified e-mail,
  the profile screen, CSRF refusal, progress, owner-only dashboard and CSV with formula-injection guard, layout jobs,
  runner authentication, logout and deletion). Workbench tests still 46 passed.
- **New emblem.** A gold wafer badge (ring with tick marks and a flat notch) with SNM at its centre, beside the name
  Silicon Atlas (`assets/brand/`). Code no longer shows `<=` as a ligature.

## 2026-12-22 · release 15: Cloudflare Pages and a 15-tool Workbench

- **New home: `https://silicon-atlas.pages.dev/`** (Cloudflare Pages, rebuilt on every push). The old
  `snmcgs03.github.io/silicon-atlas` pages forward to the same page there. Security and cache headers (`_headers`),
  short addresses such as `/workbench` and `/lab` (`_redirects`), a not-found page (`404.html`), and
  `tools/set_site_url.py` to move the whole site to another address in one command. DEPLOY.md is rewritten.
- **The Workbench grows from 5 actions to 15 tools**, all in the browser, no server and no sign-up:
  Synthesise, Schematic (RTL or gates, netlistsvg + ELK), FPGA mapping (iCE40 LUT4 or 6-input LUTs with LUT depth),
  Simulate (a stimulus language with `set/step/reset/expect/random/repeat/show`, waveform, VCD download, toggle coverage),
  Prove, Equivalence, Timing (graph STA with a SKY130-calibrated delay model: critical path, WNS/TNS, Fmax, hold, slack
  histogram), Fault simulation (grades your stimulus), ATPG (random + PODEM, redundancy proofs, reverse-order compaction),
  Scan chains (chain plans, pins, tester cycles and time), Logic BIST (maximal LFSR, MISR signature, coverage curve,
  random-resistant faults), Memory BIST (MATS+, March X/Y/C-/B/SS and retention, or your own March notation, against
  SAF, TF, CFin/CFid/CFst, address-decoder, stuck-open and retention faults), Fault diagnosis (a failing die, its tester
  log and the ranked candidate defects) and SPICE (ngspice 45 in WebAssembly: transient, DC, AC, with delay,
  threshold, -3 dB and oscillation measurements), plus a custom Yosys script.
  The engine is `book/wb/engine.js` (open, Apache-2.0); eight examples cover a counter, a FIFO, an ALU, a multiplier
  pipeline, a round-robin arbiter, an assertion, an equivalence and a redundant-logic case.
- **Tests:** `tools/wb/run_tests.sh` checks every example's stimulus, that each ATPG pattern set detects what it claims,
  that redundancy is proved, that a mutant ALU fails its checks, that the pipeline register raises Fmax, five
  textbook March results, LFSR periods 2^n - 1 for five widths and that diagnosis ranks the injected defect first:
  46 passed, 0 failed (build/wb_tests.txt).
- Third-party engines served from `assets/vendor/` with their licences: EEcircuit engine (ngspice, MIT/BSD),
  netlistsvg (MIT) and ELK (EPL-1.0). Yosys keeps loading from jsDelivr.

## 2026-12-02 · release 14: our own names, waveforms, mock interviews, My Atlas, live widgets, thirteen themes

- **Our own vocabulary.** The sections are renamed to fit the atlas: Routes (role-based paths), the Proving Ground
  (graded problems; grading is by proof), the Interview Room, the Workbench (tools) and the Legend (how to use it all).
  URLs are unchanged. The top bar stays on one line and scrolls on narrow screens.
- **Counts:** 1,045 lessons, 1,597 graded problems (1,463 Debug problems kept from 2,063 graded mutants),
  588 interview questions with 1,196 follow-ups (202 new across every area).
- **Twelve live widgets** in chapters: pipeline hazards, 1-bit vs 2-bit branch prediction, a cache simulator, MESI with
  two caches, FIFO pointers, Booth multiplication, the AXI handshake, a UART frame with clock error, the roofline,
  SECDED by hand, synchroniser MTBF, and setup/hold slack.

- **Waveform viewer in the Silicon Lab.** A failing check now shows the counterexample as a waveform (clock, single
  bits as levels, buses as values, red where your output differs from the expected one), with zoom and a cursor that
  reads every signal at a cycle; the table view is one click away. Combinational counterexamples, which were not shown
  before, now appear as an input/expected/yours table.
- **Mock interview** (`interviews.html#mock`): choose track, level, number of questions and minutes each; a timer per
  question, the model answer, one random follow-up the interviewer drills into, honest self-scoring, and a report:
  score, per-track bars, the chapters to read for what you missed, and "retry the ones I missed". Unseen and weak
  questions come first; your last rounds are listed.
- **My Atlas** (`me.html`, in the top bar): lessons read (tracked as you scroll past them), Lab problems solved,
  interview scores, a day streak and a 20-week activity map, a skill map over the 13 domains, "continue where you left
  off", three picks from your gaps, a downloadable progress card, and export/import/reset. Everything stays in the
  browser. The home-page die map moves its pin to the volume you read last ("you are here").
- **Thirteen colour themes** from the button in the top bar (or the volume sidebar): System, Iris, Midnight, Wafer,
  Cleanroom, Lab notebook, Monsoon, Oscilloscope, Gold bond, Tape-out night, Hotspot, Photonic and High contrast;
  remembered per browser and applied before the page paints.
- Phones: long code captions wrap instead of widening the page.

## 2026-12-01 · release 13: three new volumes, 1,548 Lab problems, 386 interview trees, 1,033 lessons

**The book: 17 → 20 volumes, 176 → 225 chapters (about 229,000 words).**
- **Volume 17, Design Verification** (16 chapters): why and how to verify, plans, SystemVerilog types, OOP, threads,
  constrained random, coverage, SVA, formal, a layered testbench, UVM (components, sequences, register model),
  DPI, SoC-level verification, closure. Examples in `tb/dv/` and `rtl/dv/`; `tests/run_dv.sh` runs them:
  11/11 pass, the planted `DV_BUG` is caught by the scoreboard and refuted by formal (build/dv_tests.txt).
- **Volume 18, Protocols** (17 chapters): APB, AHB, AXI, AXI-Stream, ACE/CHI, UART, SPI, I2C/I3C, CAN, JTAG, USB,
  Ethernet, PCIe, DDR, MIPI, die-to-die/UCIe, protocol VIP.
- **Volume 19, Static Timing Analysis** (16 chapters): from the timing model to sign-off, constraints, OCV, SI, MCMM,
  latches, reports, closure, low voltage, SoC and macro timing.

**The platform**
- **Lessons** (`learn.html`): every chapter section is a lesson with its own link: 1,033 lessons in 13 domains.
- **Silicon Lab: 37 → 1,548 problems.** 134 hand-written problems (66 new: arithmetic, encoders, CRCs, UART/SPI,
  timers, branch predictors, store forwarding, line codes, scramblers and more) plus 1,414 Debug problems.
  `tools/lab/mutate.py` plants one realistic bug in a reference design (23 operators: arithmetic, comparisons,
  logic, constants, bit indices, conditions, missing else, swapped arms or operands) and keeps it only if Yosys
  proves it changes behaviour within 15 s (1,503 refuted of 2,063 candidates; graded results are cached).
  Debug problems have a two-step hint (what kind of bug, then the line).
  `tools/lab/validate.py`: all 134 references pass, all 134 starters fail, every verify mutant is caught (PASS).
- **Interview trees: 40 → 386 questions, 792 follow-ups**, in 12 tracks, each linked to a chapter and often a Lab problem.
- **Search everything** (Ctrl K): lessons, chapters, Lab problems, interview questions, tracks (`search.json`).
- **Home page: the die map.** The hero is one chip die drawn as an atlas sheet: every block is a region that opens its volume
  (hover shows what it covers), buses are roads with moving packets, the clock tree is a river system, a chiplet is an
  offshore island, a compass opens Practice; map layers (roads, rivers, grid, probe) light up from the legend; the mouse is a
  probe revealing fine metal. Keyboard accessible; motion stops with reduced-motion. Top navigation gains Lessons and search.
- Tracks and the Guide cover the new volumes; phones: wide tables scroll inside themselves.
- `tools/lab/validate.mjs`: one persistent Yosys worker, per-run timeout, timings recorded.

## 2026-12-01 · release 12: the platform

Silicon Atlas becomes a learning platform around the book; every new page is generated and checked by the build.
- **Silicon Lab** (`lab.html`): 37 graded problems in four kinds: implement (21), fix (6), optimise (2), verify (4 assertion
  problems with 11 hidden buggy designs), across RTL design, protocols, RISC-V datapath and verification.
  Graded in the reader's browser by YoWASP Yosys (WebAssembly): SAT-based equivalence with a hidden reference
  (every input, or every input sequence for N cycles after reset), gate-count targets, and checkers that must
  hold on the correct design and fail on each mutant. Failures show the cycle-by-cycle trace up to the first
  difference. Progress and code are kept in the browser. `tools/lab/validate.py` proves, with the same engine,
  that every reference passes, every starter fails and every mutant is caught (build/lab_validation.txt: PASS).
- **Tracks** (`tracks.html`): 12 role-based routes (RTL, DV, architecture, SoC, protocols, PD/STA, low power and
  security, analog, embedded, accelerators, EDA, leadership) through chapters, Lab problems and interview trees,
  with Lab progress shown per track.
- **Interview trees** (`interviews.html`): 40 questions, 100 follow-ups, model answers, linked to chapters and Lab.
- **Playground** (`playground.html`): synthesise, show the netlist, prove assertions and check equivalence in
  the browser, with five worked examples.
- **Guide** (`start.html`): everything that is here and where it lives (site and repository), three ways to use it,
  four week-by-week course packs for universities, onboarding plans for four roles, FAQ.
- Shared top navigation on every page (scrolls on phones); platform band on the home page; site links in every
  volume's sidebar; sitemap includes the new pages.

## 2026-11-29 · release 11.3: ready to share

- Sharing and search: Open Graph and Twitter card tags on every page (assets/social.png, 1280x640), canonical URLs,
  sitemap.xml and robots.txt generated by the build.
- README: live-site link, badges and screenshots (assets/). `.gitattributes`: LF line endings on every platform.

## 2026-11-29 · release 11.2: the site links to its source

- Every listing included from the repository (92) has a GitHub link that opens the file at the exact lines shown.
- File and folder names in the text (51 links) open that file or folder on GitHub.
- "Source code on GitHub" in every volume's sidebar and hero card; "Source" in the home page header, hero and footer.
- Build checks: every linked path exists; every line anchor's first line matches the listing.
- New logo: a chip package with a globe on the die (silicon + atlas), in the header, the sidebar and as the browser-tab icon (book/logo.svg).

## 2026-11-28 · release 11.1: the book completed as a whole

- Every teaching chapter (172) now ends with Check yourself questions; quiz bank 268 -> 459 questions.
- No teaching chapter under 300 words: 28 chapters expanded with mechanisms, worked numbers and pitfalls
  (Vol 15 all four device chapters; Vol 16 specifications, bring-up triage, errata lifecycle, schedule critical path
  and risk register; Vol 12 physical sign-off corners and OCV by hand, after tape-out economics, memory BIST walkthrough,
  ECO flow; Vol 11 Arrhenius and Black's equation; Vol 10 PCIe bandwidth/credits/ordering/LTSSM, DDR efficiency,
  I2C pull-up sizing; Vol 13 cyclic QM cover, NLDM interpolation; Vol 14 start-up sequence, handler rules, boot
  handoff and chain of trust, Linux drivers and config; Vol 8 decode vs prefill and KV-cache capacity; Vol 9 ESD).
- Stale content corrected: "From RTL to a chip" status table (debug, CDC, UPF, MBIST, SDC were listed as missing),
  PLIC sources 7-9 and the tree arbiter, boot ROM paths, verification plan (integration now closed), Linux driver
  list, bare-metal interrupt table, Vol 0's wrong forward reference to Vol 7, Vol 7/8 "planned" references.
- SoC program count in Vol 6 now read from the campaign result (was hard-coded 30).
- "Where this leads" strip at the end of 82 chapters (forward links across volumes), homepage cleanup and
  phone-folding topic map (release 11 follow-up).

## 2026-11-27 · release 11: SoC generator

- `tools/socgen/socgen.py`: one YAML (`configs/socgen/*.yaml`) generates the SoC top (template
  `tools/socgen/soc_top_template.svt`: port list, core complex and debug copied verbatim; device fabric generated),
  mask decode parameters, file list, `soc_map.h`, linker script, device tree, IP-XACT memory map, datasheet.
  Validation reports every error (alignment, overlap, region, IRQ range/duplicates, required devices, ranges).
- `rtl/soc/soc_top.sv` is now the generator's output for `configs/socgen/atlas.yaml` (checked in; the regression
  fails if it is stale). The 32-program SoC campaign passes on it.
- `rtl/soc/soc_apb_decode.sv`: decode in its own module; GEN=1 mask decode proved equal to the hand-written decode
  for all 2^32 addresses (`tools/socgen/prove_decode.sh`, Yosys SAT), with a mutant that must fail.
- Three SoCs generated, booted and tested: atlas (reference), atlas_lite (1 hart, no DMA: CPU-copy boot, moved map),
  atlas_meter (2 harts, no flash: RAM boot, peripheral subsystem, new map). `tests/run_socgen_all.sh`: 65 checks.
- Software made map-independent: `sw/soc/soc.h`, `sw/mp/mp.h`, `sw/soc/bootrom.S` use bases, IRQ numbers and HAS_*
  flags with reference defaults (default builds byte-identical); `dbg.c` mailbox follows RAM size (`+mbox`);
  `dma.c` and `hello.c` adapt to the device set.
- `tools/socgen/ppa.py`: block-level SKY130 area/timing per configuration (cached per block and parameter set).
- Found on the way: the configurable boot ROM had lost the PLIC-enable store (caught by byte comparison); the
  debug test's mailbox lay outside a 512 KiB RAM; the generated device tree lacked the poweroff/reboot syscon.

## 2026-11-24 · release 10.1: peripheral subsystem in the SoC; roadmap

- `ps_top` is APB slot 11 of `soc_top` (0x100A_0000), PLIC sources 7/8/9, 8 muxed pads, RTC on `clk_rtc` with its
  own power controls. `sw/soc/periph.c` (generated headers only) passes on 2 and 4 harts from flash boot; the SoC
  program campaign is 32/32. `tb/i2c_eeprom.sv` is a reusable EEPROM model.
- Sign-off views updated with it: SDC (clk_rtc group, pads), UPF (PD_RTC, response clamp to ready+error, DEEP/SHIP
  states; `upf_check.py` now resolves nested instances), lint waivers, device tree (timer, I2C + EEPROM, RTC, pinmux).
- Fixed in `sw/soc/irqlat.c`: the naked handler used t1 without saving it; the run hung until the cycle limit.
- Lesson recorded: interrupt-to-software times are bounded from below only; hardware rates are checked by polling.
- `PLAN.md`: roadmap in 7 waves (SoC generator, data-centre/AI, mobile/edge/camera, FPGA/EDA, silicon operations,
  company building) and 6 capstone product case studies.

## 2026-11-24 · release 10: integration and sign-off for design engineers and SoC leads

- **Clocks, resets, crossings** (Vol 6): `rtl/soc/soc_clkrst.sv` reset synchroniser, ICG, divider, glitch-free clock
  mux, reset sequencer with cause register, APB clock-domain bridge; `tools/cdc/cdc_check.py` structural CDC check.
- **Peripheral subsystem v2** (Vol 6): registers generated from `regs/periph.json` by `tools/regs/regs.py` (RTL, C headers,
  register model, book chapter); timer/PWM, I2C controller, RTC in its own clock and power domain, pin mux.
- **Class-based verification** (Vol 4): `tb/tb_periph.sv` driver, monitor, generated register model, scoreboard,
  coverage; functional coverage 100 %, code coverage 99.2 %.
  - Bug found: I2C status showed "not busy, not done" for one clock after each command. Fixed.
- **Formal** (Vol 4): `tools/formal/formal.py` (yosys-smtbmc + z3): FIFO, arbiter, register block proved by k-induction,
  CDC bridge by BMC with two free clocks, a mutant per property set, ripple = Kogge-Stone; RTL assertions under
  `ifdef FORMAL` also run in simulation.
- **Power sign-off** (Vol 11): `tools/power/power.py` power from gate-level VCD with Liberty internal power; clock
  gating saves 35 % idle on the timer; power-aware simulation of the RTC domain with corruption and isolation checks.
- **Memory BIST** (Vol 12): `rtl/mbist/mbist.sv` March C- and MATS+, 1,400 injected faults.
- **ECO** (Vol 12): `tools/pd/eco.py` spare-cell patch of the SKY130 netlist, proved equivalent.
- **SoC lead** (Vol 6, 16): `constraints/soc_top.sdc` + `tools/sdc/sdc_check.py`; `tools/perf/soc_perf.py` QoS model;
  area budget; interrupt latency on the RTL SoC (`sw/soc/irqlat.c`); spec templates, bring-up checklist, errata,
  schedule and IP checklist, interview bank.
- Liberty reader: internal power tables, scalar tables, power templates.

## 2026-11-24 · release 9: Volumes 9-16, the full roadmap

- **Volume 9, Analog, Mixed-Signal, Clocks**: ngspice OTA (35.6 dB, 47 MHz UGB), bandgap (22.7 ppm/°C), LDO; SAR ADC
  DNL/INL, sigma-delta SNR against OSR, charge-pump PLL lock (`tools/analog/analog.py`).
- **Volume 10, High-Speed Interfaces**: `rtl/serdes/serdes_pcs.sv` 8b/10b encoder and decoder (exhaustive, both
  disparities, published vectors) and PRBS31 checker; 56 Gb/s NRZ vs PAM4 link with FFE and DFE (`tools/serdes/`).
- **Volume 11, Low Power, Security, Safety**: `rtl/sec/sec_blocks.sv` SHA-256 (equals hashlib on 259 messages),
  power-domain sequencer, Atlas-8 lock-step pair (2,000 injected faults), SECDED (39,32) (all single and double
  errors); `upf/soc_top.upf` checked against the RTL; full AES-128 key recovered by CPA, masking defeats it.
- **Volume 12, Physical Design and Tape-out**: SKY130 HD library fetched by `tools/pd/fetch_pdk.sh`; Liberty reader,
  static timing analyser, fanout repair, scan insertion and ATPG in `tools/pd/`; 13 blocks synthesised and timed;
  `rtl/tt/` + `tt/info.yaml` Tiny Tapeout Atlas-8 passing RTL, gate-level and scan-chain simulation, 99.9 % test coverage.
- **Volume 13, Inside the EDA Tools**: Quine-McCluskey, ROBDDs (adder netlists proved equal, a mutant caught),
  quadratic placement with annealing, A* global routing with negotiated congestion (`tools/eda/`).
- **Volume 14, Embedded Software**: `sw/rtos/atlas_rtos.c` preemptive RTOS with semaphores and priority-inheritance
  mutexes, tested on the RTL SoC and QEMU (inversion 21 → 5 ticks); device tree compiled with dtc.
  - Bug found on the RTL and not on QEMU: a 4,000-cycle tick was shorter than the per-tick work, so the timer
    interrupt stayed pending and the lowest task starved. Fixed: 10,000-cycle tick and overrun handling.
- **Volume 15, Emerging Hardware**: analog in-memory MVM with device variation, MZI mesh decomposition, transmon DRAG
  pulses, LIF neuron (`tools/emg/`).
- **Volume 16, Practice and Review**: engineering practice, die cost and chiplet model (`tools/prac/`), case-study
  SoCs, cheat sheet, glossary, and a quiz bank generated from all 256 "Check yourself" questions.
- New regression runners: `tests/run_{serdes,sec,pd,eda,emb,emg,prac}.sh`, added to `tests/run_all.sh`.

## 2026-11-18 · release 8: Silicon Atlas, Volumes 7 and 8, crossbar, performance counters

- Renamed **RISC-V Atlas → Silicon Atlas** ("From one transistor to a verified SoC, RISC-V inside").
- Licences: text and figures CC BY-SA 4.0 (`LICENSE-TEXT.md`), code Apache-2.0 (`LICENSE`), `NOTICE`.
- **Volume 7, DSP and Communications** (9 chapters): `rtl/dsp/` 64-point R2SDF FFT (SQNR 58.7 dB vs numpy),
  FIR (bit-exact), CORDIC (1.71 LSB worst case over all 65,536 phases), CRC-32 (vs zlib); measured SQNR vs bits,
  BER of BPSK/QPSK/16/64-QAM vs theory, Viterbi coding gain, OFDM with and without cyclic prefix, FMCW radar,
  beamforming (`tools/dsp/`).
  - Bugs found by the tests: CORDIC 8.2 LSB error without guard bits (fixed: 4 guard bits).
- **Volume 8, Accelerators** (8 chapters): `rtl/acc/acc_systolic.sv` INT8 8x8 systolic array, 200 tiles bit-exact
  vs numpy; roofline; quantisation study (FP32 0.972, INT8 0.970, INT4 0.972, INT2 0.118 accuracy).
- **AXI4 crossbar** `rtl/soc/soc_xbar.sv`: 5 seeds x 8,000 random transactions, AXI checkers on all ports.
  - Bugs found by the checkers: AR/AW and B/R selections changing while valid was waiting for ready.
- **Hardware performance counters** mhpmcounter3-6 with 8 events; exact-count test `sw/soc/hpm.c`; CoreMark on the
  SoC now reports fetch-wait and data-wait cycles. Re-run: core riscv-tests 217/217, SoC Spike lock-step 216/216,
  SoC riscv-tests 2 harts.
- Planned volumes 9-16 listed on the catalogue.

## 2026-11-18 · release 7: Volume 0, prerequisites, figures

- **Volume 0, Fundamentals** (17 chapters): electricity, MOSFET, CMOS inverter and gates, fabrication, Boolean logic,
  combinational blocks, adders and multipliers, latches and flip-flops, static timing, FSMs, memories and ECC,
  FIFOs and clock-domain crossing, SystemVerilog for synthesis, verification basics, the chip flow, Atlas-8.
  - RTL: `rtl/vol0/` (15 modules), Verilator -Wall clean; `tb/vol0/tb_v0.sv`: 11 blocks, 1,946,700 checks, 0 failures.
  - Measured: ngspice level-1 device and gate data (`tools/vol0/spice.py`), adder/multiplier gates and depth (`tools/vol0/adder_ppa.sh`).
  - Bug found by the tests before release: `2*W'(a)` (doubles a) instead of `(2*W)'(a)` (sign-extends) in the Booth multiplier.
- **Before you read** strip on every chapter (book/prereq.py); the build fails if a chapter depends on a later one.
- **Reading paths** by reader (fresher, student, software, RTL/DV engineer, architect) on the catalogue.
- **Figures** for Volumes 4-6: branch predictors, cache lookup, dual issue, out-of-order structures, MESI,
  snooping vs directory, AXI channels, store buffer, L2 MSHR states, out-of-order DRAM beats, debug path, quad SPI.
- Volume 6: new chapter "Beyond one bus: crossbars, networks-on-chip and chiplets"; CoreMark measured on the SoC.
- README: volume table was listed out of order (1, 2, 3, 6, 5, 4); fixed.
- CI: `.github/workflows/ci.yml` runs Volume 0 tests, SoC lint and the book build on every push.

## 2026-11-18 · release 6: non-blocking L2, quad SPI, Arty A7

- Non-blocking L2 home (MSHR per requester, AXI IDs, out-of-order and interleaved DRAM data, 4-line write-back buffer);
  3.2-3.4x faster on 4-hart random programs. Quad SPI (6Bh). Arty A7-100T board top, XDC, Vivado script, board simulation.
- Re-run on the final RTL: lint, riscv-tests 2 and 4 harts (217/217 each), random 300/300 and 150/150, programs 28/28,
  Spike lock-step 216/216, OpenOCD/GDB, OpenSBI 2 harts, synthesis, board simulation, Volume 5 random 800/800.

## Earlier releases

Volumes 1-6 and the audit round (PULP riscv-dbg, OpenOCD, 16550 UART, SPI XIP, watchdog, bus checkers,
Spike co-simulation, lint, synthesis, OpenSBI). See PLAN.md for the history.
