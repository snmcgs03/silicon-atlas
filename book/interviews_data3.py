"""Interview question trees, part 3."""

T3 = [
# ------------------------------------------------------------------ RTL design
("RTL design", 1, "What is the difference between wire, reg and logic?",
 "In Verilog, <code>wire</code> is a net driven by continuous assignments or ports, <code>reg</code> a variable assigned in procedural blocks (not necessarily a flop). SystemVerilog's <code>logic</code> is a 4-state variable usable in both places, as long as it has a single driver; use <code>wire</code> only for multiply-driven nets (tri-states, wired logic).",
 [("Does reg mean a flip-flop?", "No: a reg assigned in a combinational always block becomes gates."),
  ("What error does logic catch that wire does not?", "Two drivers on a logic variable is a compile error, catching accidental double assignments.")],
 "vol0.html#hdl", ""),

("RTL design", 2, "What is always_comb versus always @*?",
 "Both describe combinational logic. <code>always_comb</code> also runs once at time zero, includes signals read inside called functions in its sensitivity, forbids other blocks writing its variables, and lets tools warn about latches.",
 [("When does always @* miss a signal?", "When a function called inside reads a signal that is not an argument; always_comb includes it."),
  ("What is always_latch?", "Declares an intended latch, so tools do not warn about it.")],
 "vol0.html#hdl", ""),

("RTL design", 2, "How do you write a register file that synthesises to SRAM instead of flops?",
 "Describe it as an array with synchronous read and write in a clocked block matching a memory compiler's ports, or instantiate the generated macro directly behind a wrapper. Asynchronous reads (combinational from the array) force flops or latches.",
 [("Why does read latency matter?", "SRAM macros read synchronously: data arrives one cycle after the address, so the pipeline must plan for it."),
  ("Why wrap macros?", "To swap the technology macro for a behavioural model in simulation and FPGA builds without touching the design.")],
 "vol0.html#memories", "rvrf"),

("RTL design", 2, "What is retiming?",
 "Moving registers across combinational logic, without changing cycle-level behaviour at the boundary, to balance path delays. Synthesis tools can retime automatically within a pipeline when allowed.",
 [("What blocks retiming?", "Registers with reset values that cannot be propagated, registers visible to software or test, multiple clock domains, and keep attributes."),
  ("Does retiming change latency?", "No: it moves existing registers; pipelining adds registers and latency.")],
 "vol4.html#ppa", ""),

("RTL design", 3, "How would you implement a fast 64-bit adder?",
 "A parallel-prefix adder: generate and propagate per bit, combined in a log<sub>2</sub>(64) = 6-level prefix tree (Kogge-Stone: fewest levels, most wiring; Brent-Kung: fewer cells, 2log levels; Han-Carlson and Sklansky in between). Carry-select and carry-skip are cheaper, slower alternatives.",
 [("Why does wiring matter for Kogge-Stone?", "Long wires span the tree and fan-out stays low, but wire count and congestion grow fast."),
  ("What does synthesis do with a + b?", "It picks an architecture from a library (ripple to prefix) based on timing constraints.")],
 "vol0.html#arith", "cla4"),

("RTL design", 2, "How do you design a mod-N counter that works for any N?",
 "A register of ceil(log2 N) bits; next value is 0 when the count equals N-1, otherwise count+1. Parameterise N and compute the width with <code>$clog2(N)</code>. Terminal-count output is <code>count == N-1</code> (and enable for chaining).",
 [("What is the classic off-by-one bug?", "Comparing with N instead of N-1, producing N+1 states."),
  ("How do you divide by 2.5?", "Average over two periods: alternate dividing by 2 and 3, or use both clock edges for a 50% duty fractional divider.")],
 "vol0.html#seq", "cntfix"),

("RTL design", 2, "What are the risks of using a for loop in RTL?",
 "Loops are unrolled into parallel hardware: a long loop creates deep logic or a large priority chain; loop bounds must be constants; variables updated across iterations create serial dependencies (ripple). Readable for bit-level operations, but think about the circuit it unrolls to.",
 [("How do you get a tree instead of a chain?", "Write the reduction recursively or as a generate-built tree, or use reduction operators, which synthesis maps as trees."),
  ("Can a loop describe something sequential?", "Only if it iterates over cycles with registers; a loop inside one clocked block is still all in one cycle.")],
 "vol0.html#hdl", "prienc8"),

# ------------------------------------------------------------------ Verification
("Verification", 1, "What is the verification plan?",
 "A document listing every feature to verify, how (simulation, formal, emulation, silicon), the checks and coverage that prove it, and the sign-off criteria. It is derived from the specification and tracked to closure.",
 [("Who writes it?", "Verification, reviewed with design and architecture, because it must cover every requirement."),
  ("What are sign-off criteria?", "Typically 100% of planned functional coverage (or waived), code coverage targets, all tests passing on a stable RTL, no open critical bugs.")],
 "vol4.html#vplan", ""),

("Verification", 2, "How do you debug a failing random test?",
 "Reproduce with the same seed; find the first wrong transaction from the scoreboard message; look at the waveform around it; decide whether the bug is in the DUT, the reference model or the testbench; minimise the scenario; add a directed test and a coverage point so it stays fixed.",
 [("Why is the seed important?", "Random tests are only reproducible with the same seed and the same code."),
  ("What if the bug is in the reference model?", "Fix it too: a wrong model can mask real DUT bugs.")],
 "vol4.html#verify2", ""),

("Verification", 2, "What is the difference between $past, $rose, $fell and $stable?",
 "<code>$past(x, n)</code>: x n clocks ago (default 1). <code>$rose(x)</code>: x went 0 to 1 at this edge. <code>$fell(x)</code>: 1 to 0. <code>$stable(x)</code>: unchanged since the last edge. All sample at the assertion's clock.",
 [("What does $past return at the first cycle?", "The initial or default value, which is why checks are often guarded until a cycle after reset."),
  ("How do you write 'data stable while valid and not ready'?", "<code>valid &amp;&amp; !ready |=&gt; $stable(data)</code>.")],
 "vol4.html#formalfv", "vhs"),

("Verification", 2, "What is a cover property and why write one?",
 "<code>cover property (seq)</code> reports whether a sequence happened (simulation) or can happen (formal). Covers prove scenarios are reachable, catch over-constrained environments, and measure functional coverage of temporal behaviour.",
 [("What does a formal tool do with a cover?", "It searches for a trace that reaches it and shows the waveform, or proves it unreachable."),
  ("Give a useful cover for a FIFO.", "Full and a write in the same cycle; empty and a read in the same cycle; full then empty within N cycles.")],
 "vol4.html#formalfv", "vfifo"),

("Verification", 3, "What is emulation and when do you use it?",
 "Running the RTL on special hardware (processor-based or FPGA-based emulators) at around 1 MHz instead of a simulator's few hundred hertz. Used for software bring-up before silicon, long tests (OS boot), power estimation over real workloads, and system-level validation.",
 [("What do you lose compared to simulation?", "Visibility (limited signal capture), 4-state behaviour and some timing constructs; the design must be synthesisable."),
  ("Emulation versus FPGA prototyping?", "Emulation compiles quickly and debugs well; FPGA prototypes run faster (tens of MHz) but take longer to bring up and have less visibility.")],
 "vol4.html#vtools", ""),

("Verification", 2, "How do you test a design's reset behaviour?",
 "Check every output and register has the specified value after reset; apply reset in the middle of activity (not just at time zero) and check recovery; check reset assertion and de-assertion timing relative to the clock; for multiple domains, check the sequence.",
 [("Why reset mid-traffic?", "Bugs hide in state that is not reset, such as FIFO pointers or a pending handshake."),
  ("What is a reset-domain crossing?", "A path from a flop reset by one reset to a flop on another reset; it can capture a corrupted value when only one side resets.")],
 "vol6.html#clkrst", "rstfix"),

("Verification", 3, "What is X-propagation and how do you handle it?",
 "An unknown value from an uninitialised register or a conflicting driver. RTL semantics often hide it (an if on X takes the else branch), while silicon resolves to a real 0 or 1. Handle it with reset analysis, X-propagation simulation modes, assertions that key signals are never X (<code>!$isunknown(x)</code>), and formal X-checks.",
 [("Where do X's typically come from?", "Unreset datapath registers, uninitialised memories, out-of-range array indexes, multiple drivers."),
  ("Is an X on a datapath always a bug?", "No, not if a valid bit qualifies it; X on control signals is the danger.")],
 "vol4.html#vtools", ""),

# ------------------------------------------------------------------ Architecture
("Architecture", 2, "What is register renaming and why is it needed?",
 "Mapping architectural registers to a larger pool of physical registers so every write gets a fresh destination. It removes false dependencies (write-after-read and write-after-write), letting independent instructions run out of order.",
 [("How is a register freed?", "When a later instruction that writes the same architectural register retires, the previous physical mapping can no longer be read."),
  ("How is the map restored on a mispredict?", "From a checkpoint taken at the branch, or by walking the reorder buffer back.")],
 "vol4.html#ooo", ""),

("Architecture", 2, "What is a TLB miss handled by in RISC-V, and what is in a page-table entry?",
 "A hardware page-table walker. An Sv32 PTE holds the physical page number and bits V (valid), R/W/X (permissions; all zero means pointer to the next level), U (user accessible), G (global), A (accessed), D (dirty).",
 [("Who sets A and D?", "Either hardware during the walk or software on a page fault, per the implementation's choice."),
  ("What is a superpage?", "A leaf PTE at a non-final level, mapping a 4 MiB (Sv32) region with one entry.")],
 "vol3.html#vm", ""),

("Architecture", 2, "Why do caches have line sizes of 64 bytes?",
 "A trade-off: longer lines exploit spatial locality and amortise tag cost, but waste bandwidth on unused bytes, take longer to fill, and increase false sharing in multi-cores. 64 bytes balances these for typical workloads and DRAM burst lengths.",
 [("What is false sharing?", "Two harts writing different variables in one line, bouncing the line between caches although they share no data."),
  ("How do you fix false sharing?", "Pad or align per-hart data to line boundaries.")],
 "vol4.html#caches", ""),

("Architecture", 3, "Explain sequential consistency versus RVWMO with an example.",
 "Sequential consistency: all harts see memory operations in one global order respecting each program order. RVWMO allows many reorderings (store-load, load-load to different addresses, ...). Example: x = y = 0; hart 0: x = 1; r1 = y. Hart 1: y = 1; r2 = x. SC forbids r1 = r2 = 0; RVWMO (and TSO) allow it without fences.",
 [("Why allow it?", "Store buffers and out-of-order loads make cores faster; fences restore order only where software needs it."),
  ("Which fence restores SC behaviour here?", "<code>fence rw,rw</code> between the store and the load on each hart.")],
 "vol2.html#rvwmo", ""),

("Architecture", 2, "What does the C (compressed) extension cost and gain?",
 "16-bit encodings for common instructions: 25-30% smaller code, fewer I-cache misses. Cost: instructions are no longer 32-bit aligned, so fetch must handle instructions straddling fetch boundaries and a decompressor or wider decoder.",
 [("Why is that a problem for fetch?", "A 32-bit instruction can start at a 2-byte offset and cross a cache-line or page boundary, needing two fetches."),
  ("Why does RISC-V allow it in embedded first?", "Code size matters most where memory is expensive.")],
 "vol2.html#cext", ""),

("Architecture", 2, "What is a non-blocking cache and an MSHR?",
 "A cache that keeps serving hits (hit-under-miss) and further misses while earlier misses are outstanding. Miss status holding registers track each outstanding miss: line address, the requests waiting for it, and where the data goes.",
 [("What happens when MSHRs are full?", "The cache stalls new misses until one completes."),
  ("Why does a second miss to the same line not allocate a new MSHR?", "It merges into the existing entry (a secondary miss), avoiding duplicate fills.")],
 "vol6.html#l2dir", ""),

("Architecture", 3, "What is a directory-based coherence protocol's main race?",
 "A request for a line arrives at the home while an earlier transaction on that line is still in flight, for example a write-back crossing an invalidation. The directory uses transient states and blocks or NACKs conflicting requests until the first completes, and caches must handle invalidations for lines they are evicting.",
 [("How do you verify a coherence protocol?", "Model checking of the protocol state machines (small configurations), plus random multi-hart tests with an every-access checker."),
  ("Why separate virtual networks for requests and responses?", "So responses are never blocked behind requests, avoiding protocol deadlock.")],
 "vol5.html#coherence", ""),

# ------------------------------------------------------------------ SoC and protocols
("SoC and protocols", 1, "What is the difference between a master and a slave on a bus?",
 "A master (manager) initiates transactions: a CPU, a DMA engine. A slave (subordinate) responds: memory, a peripheral register block. An interconnect routes each master's requests to slaves by address and returns responses.",
 [("Can a block be both?", "Yes: a DMA engine has a slave port for its registers and a master port for its transfers."),
  ("What does an interconnect arbitrate?", "Which master's request a slave accepts when several target it at once.")],
 "vol6.html#socarch", ""),

("SoC and protocols", 2, "What are AXI exclusive accesses?",
 "Exclusive read and write (AxLOCK) implement atomic read-modify-write in a multi-master system: an exclusive write succeeds (EXOKAY) only if no other master wrote the location since the exclusive read. A monitor in the slave or interconnect tracks it. It underlies LR/SC on AXI.",
 [("What does the master do on failure?", "Gets OKAY instead of EXOKAY, so the store-conditional fails and software retries."),
  ("How is it different from atomic operations in AXI5?", "AXI5 atomics (AtomicStore/Load/Swap/Compare) perform the operation at the slave in one transaction.")],
 "vol6.html#buses", ""),

("SoC and protocols", 2, "What is the AMBA CHI protocol for?",
 "Coherent Hub Interface: a packet-based, layered protocol for coherent multi-core systems and NoCs. Requesters, home nodes and subordinates exchange requests, snoops, responses and data over separate channels, with credits and transaction IDs, scaling to many cores.",
 [("How does CHI differ from ACE?", "ACE is channel-based AXI with coherency extensions; CHI is packetised for scalable NoC topologies."),
  ("What is a home node?", "The point of coherence for an address range, holding the directory or snoop filter.")],
 "vol6.html#noc", ""),

("SoC and protocols", 2, "What does a register generator give you?",
 "From one description (SystemRDL, IP-XACT, YAML) it produces the RTL register block, C headers, documentation, UVM register model and test sequences, so all views agree and changes propagate.",
 [("What register access types matter?", "RW, RO, W1C (write 1 to clear), W1S, RC (clear on read), and side-effect fields, each generated consistently."),
  ("Why is W1C used for status?", "Software clears exactly the bits it handled without a read-modify-write race.")],
 "vol6.html#regmap", "apbregs"),

("SoC and protocols", 3, "How do you integrate a third-party IP block?",
 "Check its deliverables (RTL or netlist, constraints, documentation, verification collateral, licence), wrap it to your bus and clock/reset conventions, add its constraints and CDC waivers, run its tests in your environment, connect interrupts and DMA, include it in lint and power intent, and plan its physical implementation (hard macros, pins).",
 [("What usually goes wrong?", "Clock and reset assumptions, different reset polarity, unsynchronised outputs, and constraints that do not match your clocks."),
  ("How do you trust it?", "Silicon history, the vendor's coverage reports, and your own integration tests plus formal connectivity checks.")],
 "vol16.html#schedule", ""),

("SoC and protocols", 2, "What is USB, from enumeration to transfers, in one minute?",
 "A host-controlled tiered-star bus. On attach the host resets the device, reads its descriptors (device, configuration, interfaces, endpoints), assigns an address and loads a driver. Data moves in four transfer types: control, bulk, interrupt and isochronous, all scheduled by the host.",
 [("Why can a device never talk first?", "USB is host-polled: devices answer when the host asks, even for interrupt endpoints."),
  ("What changed with USB4?", "It is based on Thunderbolt 3, tunnelling USB, PCIe and DisplayPort over one link.")],
 "vol10.html#periphbus", ""),

("SoC and protocols", 2, "What is MIPI CSI-2 and where is it used?",
 "The camera serial interface: image sensors send pixel data to the SoC over one to four (or more) high-speed differential lanes using the D-PHY or C-PHY, with packets carrying lines of pixels and short packets marking frame and line boundaries.",
 [("What does the receiver need?", "PHY, lane merging, packet decoding with ECC/CRC checks, and pixel unpacking into a memory writer."),
  ("Why low-power mode on the lanes?", "D-PHY switches between high-speed differential and low-power single-ended states between bursts.")],
 "vol10.html#periphbus", ""),

# ------------------------------------------------------------------ Timing and physical
("Timing and physical", 1, "What is an SDC file and what goes in it?",
 "Synopsys Design Constraints: create_clock and generated clocks, clock uncertainty and latency, input and output delays, false paths, multicycle paths, clock groups (asynchronous), max transition and capacitance, and case analysis for modes.",
 [("Why are input and output delays needed?", "They describe the time used outside the block, so internal paths get the right budget."),
  ("What is set_clock_groups -asynchronous?", "Tells STA not to time paths between those clocks; synchronisers must be verified by CDC tools instead.")],
 "vol6.html#soclead", ""),

("Timing and physical", 2, "What is the difference between setup slack and hold slack?",
 "Setup slack = required time - arrival time on the late (max) path; negative means data arrives too late. Hold slack = arrival - required on the early (min) path; negative means data changes too soon after the edge.",
 [("What are WNS and TNS?", "Worst negative slack and total negative slack (sum over failing endpoints): they measure how far and how widely timing fails."),
  ("Why look at TNS, not just WNS?", "One bad path is a local fix; many failing paths may need architecture or constraint changes.")],
 "vol13.html#statiming", ""),

("Timing and physical", 2, "What is a floorplan, and what makes a good one?",
 "Die and core size, I/O placement, macro placement, power grid, blockages and voltage areas. Good: macros at edges with pins facing the logic, short paths between blocks that talk most, room for routing channels, clean power delivery to macros, and blocks in the same power domain grouped.",
 [("What is utilisation?", "Standard-cell area over available core area; too high causes congestion, too low wastes silicon."),
  ("Why do floorplan mistakes cost so much?", "Every later step depends on it; fixing it late means redoing placement and routing.")],
 "vol12.html#pnr", ""),

("Timing and physical", 3, "What is multi-mode multi-corner analysis?",
 "Checking timing (and often power and signal integrity) across all operating modes (functional, test, low-power states with different clocks) and process-voltage-temperature-extraction corners at once, because different paths are limited in different scenarios.",
 [("What is temperature inversion?", "At low voltages in advanced nodes, cells get faster at high temperature, so the slow corner can be cold, not hot."),
  ("How do teams keep run time down?", "Scenario reduction: drop dominated corners and analyse the rest in parallel.")],
 "vol13.html#statiming", ""),

("Timing and physical", 2, "What are transition (slew) and capacitance limits for?",
 "Library characterisation only covers a range of input slews and output loads; beyond it, delay numbers are extrapolated and unreliable. Slow transitions also increase short-circuit power and noise sensitivity. Limits are fixed by buffering and upsizing.",
 [("Where do max-transition violations usually appear?", "High-fan-out nets (resets, enables) and long wires."),
  ("Why is a reset tree buffered like a clock tree?", "Its fan-out is huge and it must reach every flop within timing.")],
 "vol12.html#synthasic", ""),

("Timing and physical", 2, "What is a tapeout checklist?",
 "Timing clean in all corners and modes, DRC/LVS/antenna/ERC clean, IR drop and EM within limits, equivalence RTL to final netlist, DFT coverage met, all IP at sign-off versions, fill done, seal ring and pads checked, documentation and sign-off approvals recorded.",
 [("What is ERC?", "Electrical rule checks: floating gates, shorted supplies, missing well ties."),
  ("Why run equivalence on the final netlist?", "ECOs and tool optimisations must not have changed function.")],
 "vol12.html#tapeout", ""),

# ------------------------------------------------------------------ CDC and reset
("CDC and reset", 1, "What is metastability?",
 "A flop sampling a changing input can enter a balanced state between 0 and 1 and take an unbounded (but statistically short) time to resolve. If downstream logic samples it before it resolves, different flops may see different values.",
 [("Can metastability be eliminated?", "No, only made improbable: synchronisers give it time to resolve."),
  ("What flop characteristics matter?", "The resolution time constant &#964; and window T<sub>0</sub>; synchroniser cells are optimised for small &#964;.")],
 "vol0.html#fifocdc", "sync2"),

("CDC and reset", 2, "How do you handle a reset that must be released in several domains in order?",
 "A reset controller sequences de-assertion: each domain's reset is synchronised to its own clock and released only after its prerequisites (clocks stable, PLL locked, earlier domains out of reset). Status flags report completion.",
 [("Why wait for PLL lock?", "Logic clocked by an unlocked PLL sees wrong frequencies and glitches."),
  ("What about debug logic?", "It is usually on a separate reset so a debugger survives a system reset.")],
 "vol6.html#clkrst", "rstsync"),

# ------------------------------------------------------------------ Low power and security
("Low power and security", 1, "What is leakage power and why did it grow?",
 "Current flowing when transistors are off: subthreshold leakage (exponential in threshold voltage), gate leakage through thin oxide, junction leakage. Scaling lowered threshold voltages and oxide thickness, so leakage became a large share of power, especially when hot.",
 [("How does temperature affect leakage?", "Roughly doubles every 10-20 &#176;C, so leakage is worst at high temperature."),
  ("How do FinFETs help?", "Better gate control lowers subthreshold leakage for the same speed.")],
 "vol11.html#lowpower", ""),

("Low power and security", 2, "What is power-aware simulation?",
 "Simulation that reads the UPF: when a domain is off its outputs go X (or the clamp value through isolation), retention saves and restores state, and supply sequencing is modelled. It finds missing isolation, wrong sequencing and software that touches a powered-off block.",
 [("Why can normal simulation not find these bugs?", "It has no concept of power; every block is always on."),
  ("What static checks complement it?", "UPF-aware checks of isolation and level-shifter placement on every crossing.")],
 "vol11.html#pwrsignoff", ""),

("Low power and security", 2, "How do you protect a JTAG port in production?",
 "Lock it by default after manufacturing (fuse), or require authentication (challenge-response) to unlock debug, with levels (non-invasive, invasive) and per-lifecycle states (development, production, return). Never leave full debug open on shipped parts.",
 [("What is a lifecycle state?", "A one-way fuse-controlled state (e.g. test, development, production, RMA) that sets what debug and test access is allowed."),
  ("Why is scan a security risk?", "Scan chains can dump and load internal state, including keys; scan must be disabled or the keys cleared in secure states.")],
 "vol11.html#hwsec", ""),

("Low power and security", 2, "What is a TRNG and how is it checked?",
 "A true random number generator harvests physical noise (ring-oscillator jitter, metastability) and conditions it with a hash or block cipher. Health tests (repetition count, adaptive proportion) run continuously to detect a failed noise source.",
 [("Why not use an LFSR?", "An LFSR is deterministic: anyone who knows its state predicts all outputs."),
  ("What uses the TRNG?", "Key generation, nonces, masking countermeasures, and seeding a DRBG.")],
 "vol11.html#hwsec", "lfsr8"),

# ------------------------------------------------------------------ Embedded and firmware
("Embedded and firmware", 1, "What is the difference between an interrupt and polling?",
 "Polling: software repeatedly reads a status register. Interrupts: the device signals the CPU, which jumps to a handler. Interrupts free the CPU and react faster to rare events; polling is simpler and can be faster for very frequent events.",
 [("What is interrupt latency made of?", "Hardware synchronisation and prioritisation, finishing the current instruction, trap entry, register saving and handler dispatch."),
  ("When does polling win?", "High-rate devices (network fast paths use busy polling to avoid per-packet interrupt overhead).")],
 "vol3.html#interrupts", ""),

("Embedded and firmware", 2, "What happens on a RISC-V trap, step by step?",
 "The hart saves the PC in mepc, the cause in mcause and extra information in mtval; copies MIE to MPIE and clears MIE; records the previous mode in MPP; switches to M mode (or S if delegated) and jumps to mtvec (direct, or base + 4&#215;cause for vectored interrupts). mret reverses it.",
 [("Why is MIE cleared?", "So the handler is not interrupted before it has saved state."),
  ("What does mtval hold for a page fault?", "The faulting virtual address.")],
 "vol1.html#traps", "csrrw"),

("Embedded and firmware", 2, "What is a linker script for?",
 "It tells the linker where each section goes in memory (code in flash, data and bss in RAM, the stack), sets load and run addresses (data loaded from flash, run in RAM), alignment, and exports symbols that start-up code uses.",
 [("What is the difference between LMA and VMA?", "Load memory address (where the bytes are stored, e.g. flash) and virtual/run address (where code expects them, e.g. RAM)."),
  ("Why keep the vector table at a fixed address?", "Hardware jumps there on reset or traps.")],
 "vol1.html#toolchain", ""),

("Embedded and firmware", 3, "How do you debug a hard fault with no debugger?",
 "Make the trap handler print mcause, mepc, mtval and the registers over UART; look up mepc in the disassembly; check the stack pointer for overflow; reproduce with smaller changes. Keep a crash log in RAM that survives a warm reset.",
 [("What does a stack overflow look like?", "A store fault or corrupted data near the stack's lower boundary; put a guard (PMP region or canary) there."),
  ("Why is a watchdog useful during debug?", "It resets a hung system so the crash log can be read after reboot.")],
 "vol14.html#baremetal", ""),

# ------------------------------------------------------------------ Analog and mixed signal
("Analog and mixed signal", 1, "How does a CMOS inverter work and where does it burn power?",
 "A PMOS pulls the output high when the input is low; an NMOS pulls it low when the input is high. Power: charging and discharging the load capacitance on each transition (dynamic), a brief short-circuit current while both conduct during the input transition, and leakage when idle.",
 [("What sets the switching threshold?", "The ratio of PMOS to NMOS strength; equal strengths put it near VDD/2."),
  ("Why is PMOS made wider?", "Holes are less mobile than electrons, so the PMOS needs more width for equal drive.")],
 "vol0.html#cmosinv", ""),

("Analog and mixed signal", 2, "What is an op-amp's gain-bandwidth product and phase margin?",
 "For a dominant-pole amplifier, gain times bandwidth is constant: a closed-loop gain of 10 gives a tenth of the unity-gain bandwidth. Phase margin is 180&#176; minus the loop phase at unity gain; below about 45-60&#176;, the closed loop rings or oscillates.",
 [("How do you compensate a two-stage op-amp?", "A Miller capacitor across the second stage splits the poles, making one dominant."),
  ("Why does a load capacitor reduce phase margin?", "It adds a pole near the unity-gain frequency.")],
 "vol9.html#opamp", ""),

("Analog and mixed signal", 2, "What is jitter in a clock and why does it matter for ADCs and SerDes?",
 "Deviation of clock edges from ideal timing. In an ADC it limits SNR: sampling a fast signal at a slightly wrong time gives an amplitude error, SNR = -20&#183;log10(2&#960; f t<sub>j</sub>). In SerDes it closes the eye horizontally and raises bit error rate.",
 [("How much jitter for 70 dB at 100 MHz input?", "About 0.5 ps rms."),
  ("Random versus deterministic jitter?", "Random is unbounded Gaussian noise; deterministic is bounded (data-dependent, periodic, duty-cycle distortion).")],
 "vol9.html#clocks", ""),

# ------------------------------------------------------------------ SerDes
("SoC and protocols", 3, "What is equalisation in a SerDes?",
 "The channel attenuates high frequencies, smearing bits into each other (inter-symbol interference). The transmitter pre-emphasises transitions (FFE), the receiver boosts high frequencies (CTLE) and cancels post-cursor ISI using past decisions (DFE).",
 [("Why can a DFE not remove pre-cursor ISI?", "It only knows past decided bits; pre-cursor ISI comes from future bits, handled by TX FFE."),
  ("What is link training for?", "Adapting equaliser settings to the actual channel at start-up.")],
 "vol10.html#equalise", ""),

("SoC and protocols", 2, "What is 8b/10b versus 128b/130b encoding?",
 "8b/10b maps each byte to a 10-bit symbol with guaranteed transitions and DC balance (20% overhead), plus control symbols. 128b/130b adds a 2-bit sync header to 128 scrambled bits (1.5% overhead), relying on scrambling for transitions.",
 [("Why scramble?", "To avoid long runs and spectral peaks without the overhead of 8b/10b."),
  ("Why did PCIe Gen6 move to PAM4 and FLITs?", "Double data rate without doubling the symbol rate, with forward error correction on fixed-size FLITs.")],
 "vol10.html#pcs", "crc8"),

# ------------------------------------------------------------------ FPGA and accelerators
("FPGA and accelerators", 2, "What is high-level synthesis and when is it a good choice?",
 "Compiling C/C++ (with pragmas) into RTL: the tool schedules operations into cycles, allocates resources and binds them. Good for regular datapaths (DSP, image processing, ML kernels) and design-space exploration; less good for control-heavy blocks and protocols with strict cycle behaviour.",
 [("What do pragmas control?", "Pipelining (initiation interval), unrolling, array partitioning, interfaces."),
  ("How do you verify HLS output?", "C simulation with a testbench, then co-simulation of the generated RTL against the same tests.")],
 "vol8.html#cgrahls", ""),

("FPGA and accelerators", 2, "What is the difference between a DSP slice and LUT logic in an FPGA for arithmetic?",
 "DSP slices are hard multiply-accumulate blocks with pre-adders and pipeline registers: fast and power-efficient for multiplications. LUT-based multipliers are slower and large. Use DSP slices for wide multiplies and MACs, LUTs for small or constant operations.",
 [("How do you make synthesis use DSP pipeline registers?", "Register inputs and outputs in RTL around the multiply so the tool can pack them into the slice."),
  ("Why does a 27&#215;18 multiplier size matter?", "Wider operands need several slices; matching slice widths saves resources.")],
 "vol8.html#fpgaarch", "booth"),

# ------------------------------------------------------------------ DSP
("DSP", 2, "What is fixed-point arithmetic and Q-format?",
 "Representing fractional numbers as integers with an implied binary point. Qm.n has m integer and n fractional bits. Multiplying Qa.b by Qc.d gives Q(a+c).(b+d); results are rounded and saturated back to the working format.",
 [("Rounding versus truncation?", "Truncation adds a negative bias; round-to-nearest adds half an LSB before truncating."),
  ("Why saturate instead of wrapping?", "Wrapping turns a slight overflow into a huge error of the opposite sign.")],
 "vol7.html#fixedpt", "satadd8"),

("DSP", 3, "What is OFDM and why does every modern radio use it?",
 "Data is spread over many narrow orthogonal subcarriers using an IFFT at the transmitter and an FFT at the receiver. A cyclic prefix absorbs multipath echoes, so each subcarrier sees a flat channel and equalisation is one complex multiply per subcarrier.",
 [("What does the cyclic prefix cost?", "Overhead (often around 7%) and it must be longer than the channel's delay spread."),
  ("What is OFDM's weakness?", "High peak-to-average power ratio, demanding linear power amplifiers.")],
 "vol7.html#ofdm", ""),

# ------------------------------------------------------------------ Engineering practice
("Engineering practice", 1, "What is a design review and what do you look for?",
 "A structured review of a specification, micro-architecture or code by peers. Look for: missing requirements, corner cases (reset, back-pressure, errors, overflow), clock and reset domains, verification hooks, timing risks, power, testability, and readable code.",
 [("When is a review most valuable?", "Early: micro-architecture reviews catch problems before they are expensive."),
  ("How do you keep reviews effective?", "Checklists, small scope per session, and recorded actions.")],
 "vol16.html#practice", ""),

("Engineering practice", 2, "Build or buy an IP block: how do you decide?",
 "Consider schedule, team expertise, differentiation (is it your value?), cost (licence and royalties versus engineering), risk (silicon-proven vs new), integration effort and long-term ownership (bugs, new nodes).",
 [("What IP is almost always bought?", "PHYs (DDR, PCIe, USB SerDes), standard-cell libraries and memory compilers: analog and process-specific."),
  ("What do you insist on from a vendor?", "Silicon proof, verification evidence, documentation, support and deliverables for your flow.")],
 "vol16.html#schedule", ""),

("Engineering practice", 2, "What is version control discipline for hardware projects?",
 "Everything in git (RTL, tests, constraints, scripts), small reviewed commits, a protected main branch with CI running lint and smoke tests, tags for every netlist and tapeout release, and reproducible builds from a tag.",
 [("Why tag netlist drops?", "To know exactly which RTL produced a netlist or silicon, years later."),
  ("What runs in CI?", "Lint, a fast regression, synthesis smoke tests, formal checks on small blocks.")],
 "vol16.html#practice", ""),

("Engineering practice", 2, "How do you bring up a new board with your chip?",
 "Power rails and sequencing first, then clocks and reset, then JTAG connectivity (IDCODE), then the boot ROM's UART output, then memory (DRAM training), then flash boot, then peripherals one by one, with a checklist and results recorded.",
 [("Why check JTAG IDCODE early?", "It proves power, clock, reset and the debug path work with no software."),
  ("What is a bring-up checklist?", "An ordered list of tests with expected results, so failures are found in the cheapest order.")],
 "vol16.html#bringup", ""),
]
