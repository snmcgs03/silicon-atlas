"""Interview questions: a question, a model answer, then the follow-ups an interviewer asks
next, each with its own answer. Every tree links to the chapter that teaches it and, where one
exists, to a Proving Ground problem that exercises it.
Fields: (track, level 1-3, question, answer, [(follow-up, answer), ...], chapter link, lab id or "")
"""

T = [
# ------------------------------------------------------------------ RTL design
("RTL design", 1, "What is the difference between blocking and non-blocking assignment, and which do you use where?",
 "<code>=</code> (blocking) updates immediately, so later statements in the same block see the new value. <code>&lt;=</code> (non-blocking) samples every right-hand side first and updates all left-hand sides at the end of the time step. Rule: <b>non-blocking in clocked blocks</b> (every flop sees the pre-edge values, so a chain of registers is a pipeline), <b>blocking in combinational blocks</b> (the block reads like a sequence of gates).",
 [("What goes wrong if you use blocking in a clocked shift register?", "Each line sees the value the line above just wrote, so three stages collapse into one: <code>s1=d; s2=s1; q=s2;</code> makes <code>q</code> follow <code>d</code> after one clock. Simulation and synthesis may also disagree depending on statement order."),
  ("Can you mix them in one always block?", "Legal but a lint error in every serious flow: it makes the block's meaning depend on statement order and invites simulation/synthesis mismatch. Split the block instead."),
  ("Why can a race appear between two clocked blocks using blocking assignments?", "Both blocks are triggered by the same edge in an undefined order. If block A writes <code>x = ...</code> and block B reads <code>x</code>, B sees either the old or the new value depending on the simulator's scheduling. Non-blocking defers the update to the NBA region, after every block has read.")],
 "vol0.html#hdl", "blockfix"),

("RTL design", 1, "How does a latch get inferred, and why do you usually not want one?",
 "A combinational block (<code>always_comb</code> / <code>always @*</code>) that does not assign an output on every path must remember the old value, so synthesis builds a level-sensitive latch. It is usually unintended: latches make timing analysis harder (time borrowing, transparent paths), are hard to test with scan, and the simulation of the incomplete block may not match the gates.",
 [("How do you prevent it?", "Assign a default at the top of the block (<code>y = '0; nxt = state;</code>), give every <code>case</code> a <code>default</code>, cover every <code>if</code> with an <code>else</code>. <code>always_comb</code> makes tools warn; lint (Verilator <code>LATCH</code>, Spyglass) flags it."),
  ("When is a latch the right choice?", "Clock gating cells (an active-low latch on the enable makes a glitch-free gate), some high-performance designs that use time borrowing, and very area-sensitive register files. Always instantiated on purpose, never inferred by accident.")],
 "vol0.html#seq", ""),

("RTL design", 2, "Design a FIFO. How do you generate full and empty?",
 "Storage of 2<sup>N</sup> entries, a write pointer and a read pointer. Either keep a count (<code>full = count == DEPTH</code>), or make the pointers one bit wider than the address: <b>empty</b> when the pointers are equal, <b>full</b> when the address bits are equal and the extra (wrap) bits differ. Gate the push with <code>!full</code> and the pop with <code>!empty</code>.",
 [("Why the extra pointer bit?", "With N-bit pointers, equal pointers mean either empty or full; the extra bit records how many times each pointer has wrapped, which tells them apart without a counter."),
  ("What changes when write and read are in different clock domains?", "Pointers cross domains, so they are Gray-coded (only one bit changes per increment) and synchronised with two flops; full is computed in the write domain against the synchronised read pointer, empty in the read domain. Both flags are pessimistic, never wrong."),
  ("What is a first-word-fall-through FIFO?", "The head entry is visible on <code>rdata</code> without a read request; the read acknowledges it. A standard FIFO instead presents data one cycle after <code>rd</code>.")],
 "vol0.html#fifocdc", "fifo4"),

("RTL design", 2, "How would you build a round-robin arbiter?",
 "Keep a priority pointer. Rotate the request vector so the pointer's position is bit 0, apply a fixed-priority pick (lowest set bit: <code>r &amp; -r</code>), rotate the grant back. After a grant to k, set the pointer to k+1 so k becomes lowest priority. Alternative: two fixed-priority arbiters, one on <code>req &amp; mask</code> (requests above the last winner) and one on <code>req</code>, using the masked one when it has any request.",
 [("Is it starvation-free?", "Yes: after a requester is granted it moves to lowest priority, so any requester that keeps asking is served within N grants."),
  ("How do you make it weighted?", "Give each requester a credit counter loaded from its weight; a requester with zero credit is masked; reload all credits when every remaining requester is out. That is a deficit/weighted round-robin, common in NoC and DRAM schedulers."),
  ("What is the critical path?", "The rotate-pick-rotate is O(log N) levels of muxes plus the priority chain; for large N use a parallel-prefix (thermometer) structure instead of a ripple chain.")],
 "vol0.html#fifocdc", "rrarb4"),

("RTL design", 2, "Moore versus Mealy: what is the difference and when do you choose each?",
 "Moore outputs depend only on the state, so they change only on clock edges and are glitch-free if registered. Mealy outputs depend on state and inputs, so they react in the same cycle with fewer states, but create combinational paths from input to output.",
 [("Detect 1011 on a serial line: how many states for each?", "Mealy: 4 (idle, saw 1, saw 10, saw 101) with the output on the transition. Moore: 5, the extra state meaning 'just saw 1011'."),
  ("Why do designers often register Mealy outputs?", "To cut the input-to-output combinational path between blocks, which otherwise chains timing across module boundaries; the cost is one cycle of latency."),
  ("How do you choose a state encoding?", "Binary for few flops; one-hot for speed and simple next-state logic (common in FPGAs); Gray when states advance sequentially and are observed across a clock domain. Let synthesis re-encode unless the encoding is visible.")],
 "vol0.html#fsm", "seq1011"),

("RTL design", 3, "How would you implement a leading-zero counter for a 32-bit word fast?",
 "As a tree: split into groups of 4 bits, compute for each group 'all zero' and a 2-bit count; then combine pairs: if the left half is all zero the count is half-width plus the right count, otherwise the left count. log<sub>2</sub>(N) levels of 2:1 muxes, versus a 32-deep priority chain.",
 [("Where is this used?", "Floating-point normalisation after subtraction, priority encoders, integer <code>clz</code> (Zbb), and finding the first free entry in a free list."),
  ("How do you anticipate it instead of computing it after the add?", "Leading-zero anticipation (LZA) predicts the shift from the adder inputs in parallel with the addition, possibly off by one, which a final 1-bit correction fixes.")],
 "vol0.html#arith", "lzc16"),

("RTL design", 2, "What is a valid/ready handshake and what rules must both sides follow?",
 "A transfer happens on a cycle where both <code>valid</code> and <code>ready</code> are 1. The source must not wait for <code>ready</code> before asserting <code>valid</code>, and once <code>valid</code> is up it must hold it and the data stable until the transfer. The sink may wait for <code>valid</code> before asserting <code>ready</code>, and may drop <code>ready</code> freely.",
 [("Why must the source not wait for ready?", "If both sides waited for each other, the channel deadlocks. AXI states this rule explicitly."),
  ("How do you break a long combinational ready path?", "A skid buffer: a register slice with a second register that holds the item that arrives in the cycle <code>ready</code> drops, so <code>s_ready</code> can be registered."),
  ("How do you verify the rule?", "With assertions: if last cycle had valid and not ready, this cycle valid is still 1 and data equals its past value.")],
 "vol6.html#buses", "slice"),

# ------------------------------------------------------------------ Verification
("Verification", 1, "What is the difference between a directed test and a constrained-random test?",
 "A directed test drives one scenario the engineer wrote. Constrained-random drives randomised stimulus within legal constraints, many seeds, and relies on a <b>checker</b> (scoreboard, reference model, assertions) to judge every outcome and on <b>functional coverage</b> to show what has actually been exercised.",
 [("If random tests pass, why do you still need coverage?", "Passing only says nothing failed in what ran. Coverage shows whether the interesting cases (full FIFO with simultaneous push and pop, every opcode with every hazard) ran at all."),
  ("When are directed tests still the right tool?", "Bring-up, reproducing a specific bug, corner cases that random constraints reach with negligible probability, and compliance suites."),
  ("What closes the last few coverage holes?", "Constraint tuning, directed sequences for the remaining bins, or formal proof of the corner; waivers for bins that are genuinely unreachable, reviewed.")],
 "vol4.html#vtools", ""),

("Verification", 2, "Walk me through the components of a UVM environment.",
 "<b>Sequence item</b> (the transaction), <b>sequence</b> (generates items), <b>sequencer</b> (arbitrates sequences to the driver), <b>driver</b> (turns items into pin activity), <b>monitor</b> (turns pin activity back into items), <b>agent</b> (sequencer+driver+monitor per interface, active or passive), <b>scoreboard</b> (compares against a reference model), <b>coverage collector</b>, <b>env</b> (the agents and checkers), <b>test</b> (configures the env and starts sequences). The <b>factory</b> allows overriding types; the <b>config DB</b> passes handles and settings down; <b>phases</b> order build, connect, run and report.",
 [("Why is the monitor separate from the driver?", "So checking never depends on what the driver intended: the monitor reports what really happened on the pins, and a passive agent (only a monitor) can be reused at SoC level where the RTL drives the interface."),
  ("What does the factory buy you?", "A test can replace a component or transaction type (an error-injecting driver, an extended item) without editing the environment, using <code>set_type_override</code>."),
  ("How does a test end?", "With objections: sequences raise an objection while they run; the run phase ends when all objections drop, after an optional drain time.")],
 "vol4.html#uvmenv", ""),

("Verification", 2, "What is a scoreboard and how do you handle out-of-order responses?",
 "A scoreboard receives expected transactions (from a reference model fed by the input monitor) and actual transactions (from the output monitor) and compares them. In-order: a FIFO of expected items, pop and compare. Out-of-order: key expected items by an ID (AXI ID, tag) in an associative array and match on arrival; at end of test, anything left is a missing response.",
 [("What do you check at the end of the test?", "That every queue is empty: an expected item never matched is a dropped transaction, which a pure compare-on-arrival scoreboard would never report."),
  ("Where does the reference model come from?", "A transaction-level model in SystemVerilog, C via DPI, or an ISS for processors (the book's cores run in lock-step with Spike and the Sail model).")],
 "vol4.html#uvmenv", ""),

("Verification", 2, "Write an assertion that says 'every request is granted within 4 cycles'.",
 "<code>assert property (@(posedge clk) disable iff (rst) req |-&gt; ##[0:4] gnt);</code>. <code>|-&gt;</code> is overlapping implication (the check starts in the same cycle as <code>req</code>); <code>##[0:4]</code> allows the grant in that cycle or any of the next four.",
 [("What is the difference between |-> and |=>?", "<code>|=&gt;</code> is non-overlapping: the consequent starts one cycle after the antecedent. <code>a |=&gt; b</code> equals <code>a |-&gt; ##1 b</code>."),
  ("Why disable iff reset?", "During reset the design is not obliged to follow the protocol; without it the assertion fails spuriously, and an attempt that started before reset is cancelled."),
  ("How do you make sure the assertion is not vacuous?", "Cover the antecedent (<code>cover property (req)</code>) and the full sequence; a formal tool or the simulator reports properties that never triggered.")],
 "vol4.html#formalfv", "vhs"),

("Verification", 3, "When would you use formal verification instead of simulation?",
 "For control logic with a large state space and small data: arbiters, FIFOs, handshakes, cache-coherence protocols, decoders, CDC structures, security properties. Formal explores every input sequence up to a bound (BMC) or proves a property for all time (induction), finds corner cases random simulation misses, and needs no testbench stimulus, only assumptions on the inputs.",
 [("What are the limits?", "State-space explosion on wide datapaths (multipliers, floating point) and deep sequential designs; proofs may only reach a bounded depth, so you must argue that the bound covers the design's sequential depth."),
  ("What is equivalence checking?", "Proving two designs compute the same outputs: RTL against gate netlist after synthesis, or before and after an ECO. It is the most widely used formal tool in industry."),
  ("What is an over-constrained assumption and why is it dangerous?", "An assumption that rules out legal behaviour; proofs then pass vacuously for the excluded cases. Mitigate with covers that must be reachable and by reviewing every assume.")],
 "vol4.html#formalfv", "varb"),

("Verification", 2, "What is functional coverage versus code coverage?",
 "Code coverage (line, branch, toggle, FSM, expression) is measured automatically from the RTL and shows what code executed. Functional coverage is written by the verification engineer (covergroups, cover properties) from the specification and shows which features and scenarios occurred. 100% code coverage with missing features is common; functional coverage is the closure metric.",
 [("What is cross coverage?", "Coverage of combinations, for example opcode &#215; hazard type, or burst length &#215; address alignment. Crosses grow fast, so bins are chosen and illegal combinations excluded."),
  ("What do you do with unreachable code-coverage holes?", "Prove them unreachable (formal), then waive with a reviewed reason; or remove dead code.")],
 "vol4.html#vplan", ""),

("Verification", 3, "How do you verify a processor?",
 "Layered: directed ISA tests (riscv-tests), compliance against a golden model (riscv-arch-test with Sail), constrained-random instruction streams (riscv-dv) and <b>lock-step co-simulation</b> against an ISS (every retired instruction's PC, register write and memory access compared), plus formal on control blocks, performance counters checked against expectation, and real software (OS boot, CoreMark). Coverage across opcodes, hazards, exceptions and CSR states drives closure.",
 [("Why is lock-step co-simulation so effective?", "It catches the bug at the first wrong instruction, with full context, instead of when a program later prints a wrong answer millions of cycles away."),
  ("What is hard to compare in lock-step?", "Asynchronous events: interrupts, other harts' stores, timers, and implementation-defined behaviour. The ISS is told when the RTL took an interrupt and what value a racing load observed.")],
 "vol4.html#verify2", ""),

# ------------------------------------------------------------------ Architecture
("Architecture", 1, "What are the five classic pipeline stages and what hazards appear?",
 "Fetch, decode/register read, execute, memory, write-back. <b>Data hazards</b>: an instruction needs a result not yet written (fixed by forwarding, or a stall for load-use). <b>Control hazards</b>: the next PC is unknown until a branch resolves (fixed by prediction and flush). <b>Structural hazards</b>: two instructions want one resource (a single memory port).",
 [("Why can't forwarding remove the load-use stall?", "The load's data is only available at the end of the memory stage, but the dependent instruction needs it at the start of execute in the next cycle; one bubble is unavoidable in a classic 5-stage pipeline."),
  ("What is the branch penalty and how do you reduce it?", "The number of wrongly fetched instructions flushed on a misprediction (resolution stage minus fetch). Resolve earlier, predict better (BTB, BHT, return-address stack), or fetch both paths."),
  ("What makes traps precise?", "Every instruction older than the faulting one has completed and none younger has changed architectural state; exceptions are recorded in the pipeline and taken in order at commit.")],
 "vol1.html#pipeline", "rvalu"),

("Architecture", 2, "Explain a 2-bit saturating branch predictor and why it beats 1 bit.",
 "Each entry is a counter 0..3; predict taken when the counter is 2 or 3; taken branches increment, not-taken decrement, saturating. A loop branch mispredicts once per loop exit instead of twice: one not-taken outcome moves a strongly-taken counter only to weakly-taken.",
 [("What do global history and gshare add?", "Correlation between branches: index the table with the PC XOR the recent outcomes so the same branch gets different counters in different contexts."),
  ("What is a BTB for?", "Knowing the target and that the instruction is a branch at fetch time, before decode, so the predicted path is fetched with no bubble."),
  ("What is TAGE, in one line?", "Several tagged tables indexed with geometrically longer histories; the longest matching history provides the prediction. It is the basis of most modern high-end predictors.")],
 "vol4.html#bpred", "updown"),

("Architecture", 2, "How does a cache work? Explain the address split and the 3 Cs.",
 "The address splits into <b>tag | index | offset</b>: the offset picks the byte in a line, the index picks the set, the tag is compared against every way of the set. Misses are <b>compulsory</b> (first touch), <b>capacity</b> (working set too large), <b>conflict</b> (too many lines map to one set).",
 [("Write-back versus write-through?", "Write-back updates only the cache and writes the line back on eviction (dirty bit), saving bandwidth; write-through writes memory every store, simpler coherence, usually with a write buffer."),
  ("Why is the L1 usually virtually indexed, physically tagged?", "The index comes from address bits that are the same in the virtual and physical address (inside the page offset), so the cache and TLB look-ups run in parallel without aliasing."),
  ("How do you reduce miss penalty?", "Critical-word-first, early restart, a non-blocking cache with MSHRs, prefetching, and a victim cache for conflict misses.")],
 "vol4.html#caches", ""),

("Architecture", 3, "What does out-of-order execution need, structurally?",
 "Register renaming (a map table and a free list of physical registers) to remove WAR/WAW hazards; issue queues where instructions wait for operands; wake-up and select logic; a reorder buffer (ROB) that retires in program order and makes exceptions precise; a load-store queue that orders memory operations and forwards stores to loads; branch checkpoints to recover from mispredictions.",
 [("Why retire in order if you execute out of order?", "Precise exceptions and interrupts, and recovery: architectural state only changes at retirement, so a misprediction or fault discards everything younger."),
  ("What limits the window size?", "ROB, physical registers, issue-queue entries (wake-up/select scales badly), load/store queues, and power; and in the end branch prediction accuracy, since a large window is mostly wrong-path on a misprediction."),
  ("What is memory disambiguation?", "Letting a load run before older stores whose addresses are unknown, predicting no conflict, and replaying if a store later turns out to alias.")],
 "vol4.html#ooo", ""),

("Architecture", 2, "Explain MESI. Why is the E state there?",
 "Each cached line is Modified (dirty, only copy), Exclusive (clean, only copy), Shared (clean, maybe other copies) or Invalid. A write needs M: from S it must invalidate other copies first. <b>E</b> lets a core that read a line nobody else has later write it silently (E to M) without a bus transaction, which is the common case for private data.",
 [("Snooping versus directory?", "Snooping broadcasts every miss to all caches: simple, bandwidth-limited to a few cores. A directory at the home node records which caches hold the line and sends targeted invalidations: scales to many cores."),
  ("What are O (MOESI) and F (MESIF) for?", "O lets a dirty line be shared without writing it back, with the owner supplying data; F designates one sharer to forward clean data, so a read miss is served by a cache rather than memory."),
  ("Coherence versus consistency?", "Coherence orders writes to one address. Consistency (the memory model, RVWMO, TSO) orders accesses to different addresses as seen by other harts; fences and acquire/release enforce it.")],
 "vol5.html#coherence", ""),

("Architecture", 1, "How does RISC-V encode immediates, and why is it shuffled?",
 "Six formats (R, I, S, B, U, J). The sign bit is always instruction bit 31, and register fields (rs1, rs2, rd) are always in the same places, so decode reads registers and sign-extends in parallel with figuring out the format. Immediate bits are placed to maximise overlap between formats, which is why B and J look scrambled.",
 [("Why do B and J immediates omit bit 0?", "Branch and jump targets are multiples of 2 (16-bit instructions with C), so bit 0 is always 0 and the range doubles."),
  ("How do you load a 32-bit constant?", "<code>lui</code> the upper 20 bits, <code>addi</code> the lower 12; because <code>addi</code> sign-extends, add 1 to the upper part when bit 11 of the constant is 1.")],
 "vol1.html#formats", "rvimm"),

("Architecture", 2, "What is virtual memory and what does the TLB do?",
 "Each process sees its own virtual address space; a page table (Sv32: two levels, 4 KiB pages) maps virtual pages to physical pages with permissions. The MMU walks the table on a miss; the <b>TLB</b> caches recent translations so most accesses translate in parallel with the cache look-up.",
 [("What happens on a TLB miss in RISC-V?", "The hardware page-table walker reads the page table (from cache or memory); if the entry is invalid or permissions fail, a page-fault exception goes to the OS."),
  ("What is sfence.vma for?", "The OS executes it after changing page tables, so stale TLB entries are flushed; without it the hardware may keep using the old translation."),
  ("Why do huge pages help?", "One TLB entry covers 4 MiB (Sv32 megapage) instead of 4 KiB, so large working sets miss the TLB far less.")],
 "vol3.html#vm", ""),

# ------------------------------------------------------------------ SoC and protocols
("SoC and protocols", 1, "Compare AXI, AHB and APB.",
 "<b>APB</b>: simple, unpipelined, two-phase (setup, access), for low-bandwidth registers. <b>AHB</b>: pipelined address and data phases, single outstanding transfer per master, bursts; older high-performance bus. <b>AXI</b>: five independent channels (AW, W, B, AR, R) with valid/ready each, multiple outstanding transactions, IDs with out-of-order completion, bursts; the standard for high-performance interconnect.",
 [("Why does AXI separate the write address and write data channels?", "So data can flow independently of addresses (write data before or after its address), the interconnect can buffer them separately, and many addresses can be outstanding."),
  ("What does an AXI ID do?", "Transactions with the same ID must complete in order; different IDs may complete out of order, so a slave can return a fast response before a slow one."),
  ("What does a bridge from AXI to APB have to do?", "Accept one AXI transaction, run the APB setup/access phases (waiting on PREADY), convert PSLVERR to SLVERR, and serialise: APB has no outstanding transactions.")],
 "vol6.html#buses", "apbregs"),

("SoC and protocols", 2, "What is in a boot ROM, and what happens from reset to main()?",
 "Reset vector in ROM; the ROM sets up a minimal stack, initialises clocks/pads if needed, reads boot-mode straps, and loads or maps the next stage (SPI flash in XIP or copied to RAM, UART download, or debugger). Then the firmware's start-up code (crt0) sets the stack and global pointer, copies .data, zeroes .bss, sets the trap vector and calls main. Secondary harts wait in a loop for a release flag or an IPI.",
 [("How does secure boot change this?", "The ROM (immutable root of trust) verifies a signature over the next stage with a public key whose hash is in OTP before jumping to it; each stage verifies the next."),
  ("Why do the other harts park in the ROM?", "Only one hart should initialise memory and devices; the others wait (wfi plus a mailbox or software interrupt) until the boot hart releases them to the OS entry point.")],
 "vol6.html#bootflow", ""),

("SoC and protocols", 2, "How does an interrupt travel from a UART to the CPU in a RISC-V SoC?",
 "The UART raises a level interrupt into the <b>PLIC</b> source. The PLIC compares its priority against each hart context's threshold and enable bits and asserts the hart's external interrupt (MEIP/SEIP). If <code>mie.MEIE</code> and <code>mstatus.MIE</code> are set, the hart traps to <code>mtvec</code>; the handler <b>claims</b> the source ID from the PLIC, services the UART (which clears its request) and <b>completes</b> the ID.",
 [("What do the CLINT/ACLINT provide instead?", "Per-hart timer (<code>mtime</code>/<code>mtimecmp</code>) and software interrupts (IPIs), which are not routed through the PLIC."),
  ("What is interrupt latency made of?", "Synchronisation into the core, finishing or flushing in-flight instructions, the trap entry, saving registers in the handler, and the claim read over the bus; the book measures it cycle by cycle on the SoC.")],
 "vol6.html#plic", ""),

("SoC and protocols", 2, "Describe UART, SPI and I2C in one line each, and when you pick each.",
 "<b>UART</b>: asynchronous, two wires (TX/RX), start bit + data + optional parity + stop, both sides agree on the baud rate; consoles and modems. <b>SPI</b>: synchronous, master drives SCLK, MOSI/MISO, one chip select per device, full duplex, tens of MHz; flash, displays, ADCs. <b>I2C</b>: two open-drain wires (SCL, SDA) shared by many devices with 7-bit addresses, ACK per byte, 100 kHz to 1 MHz (3.4 MHz HS); sensors, EEPROMs, PMICs.",
 [("Why does I2C need pull-ups?", "Lines are open-drain: devices only pull low; the resistor pulls high. That allows wired-AND arbitration and clock stretching."),
  ("What are CPOL and CPHA in SPI?", "Clock idle level and which edge samples data; the four combinations are SPI modes 0-3, and both ends must match."),
  ("What does I3C add over I2C?", "Push-pull high-speed data (12.5 MHz), in-band interrupts, dynamic addressing, while still coexisting with legacy I2C devices.")],
 "vol10.html#periphbus", "uarttx"),

("SoC and protocols", 3, "What does a DMA engine need to be coherent with the caches?",
 "Either the hardware keeps it coherent (the DMA's reads snoop or look up the caches/directory and its writes invalidate cached copies, as an I/O-coherent master), or software does: clean (write back) the buffer before a device reads it and invalidate before the CPU reads what the device wrote, with buffers aligned to cache lines.",
 [("Why must software buffers be cache-line aligned for non-coherent DMA?", "Invalidating a line that is shared with unrelated data would throw away the CPU's writes to that data."),
  ("How does the book's SoC do it?", "The DMA is a coherent master: it goes through the directory L2, so invalidations and write-backs happen in hardware.")],
 "vol6.html#dmaio", ""),

# ------------------------------------------------------------------ Timing and physical
("Timing and physical", 1, "Define setup and hold time and write the two timing checks.",
 "Setup: data must be stable for t<sub>su</sub> before the capturing edge. Hold: stable for t<sub>h</sub> after it. For a launch-capture pair with clock skew s (capture clock later by s): <b>setup</b>: t<sub>clk-q</sub> + t<sub>comb,max</sub> + t<sub>su</sub> &#8804; T + s. <b>Hold</b>: t<sub>clk-q</sub> + t<sub>comb,min</sub> &#8805; t<sub>h</sub> + s.",
 [("Which one can you fix by lowering the clock frequency?", "Setup only. Hold does not depend on the period, so a hold violation fails at any frequency and must be fixed in the silicon (delay cells)."),
  ("Is positive skew good or bad?", "Good for setup on that path (more time), bad for hold; and it takes time away from the next path that starts at the capturing flop."),
  ("What happens physically when setup is violated?", "The flop may capture the wrong value or go metastable: its output settles late to an unpredictable value.")],
 "vol0.html#timing", ""),

("Timing and physical", 2, "What are false paths and multicycle paths? Give an example of each.",
 "A <b>false path</b> exists in the netlist but can never propagate a transition that matters: for example between two asynchronous clock domains (handled by synchronisers) or through a static configuration register. A <b>multicycle path</b> is allowed N cycles: for example a divider whose result is only sampled N cycles after the inputs change, enforced by an enable.",
 [("When you set a multicycle setup of 2, what happens to hold?", "The hold check moves too unless you also set a multicycle hold of 1; otherwise the tool checks hold against the wrong edge and inserts huge, useless delay."),
  ("Why are false paths dangerous?", "A wrong exception hides a real path: sign-off becomes clean while silicon fails. Every exception should be reviewed and, where possible, checked (CDC tools, formal).")],
 "vol6.html#soclead", ""),

("Timing and physical", 2, "Walk through the physical design flow from netlist to GDS.",
 "Floorplan (die size, macro placement, IO, power grid), placement (cells, then optimisation), clock tree synthesis (buffer the clock to meet skew and transition), routing (global then detailed), then sign-off: STA across corners, DRC/LVS, IR drop and electromigration, antenna, and ECOs to fix what remains; then GDS.",
 [("Why is hold fixed after CTS and not before?", "Before CTS clocks are ideal (zero skew); hold depends on real skew, so fixing earlier would insert buffers based on wrong numbers."),
  ("What is congestion and what do you do about it?", "More wires needed than routing tracks in a region; fix with cell spreading, placement blockages, re-floorplanning macros, or logic restructuring."),
  ("What does LVS check?", "That the layout's extracted transistor netlist matches the schematic/netlist: same devices, same connections.")],
 "vol12.html#pnr", ""),

("Timing and physical", 3, "What is on-chip variation and how does STA account for it?",
 "Delays differ across the die (process, voltage, temperature gradients), so launch and capture clock paths may be faster or slower than nominal. STA applies derates (OCV), position- and depth-aware derates (AOCV) or statistical delay distributions (POCV/SOCV) so the late path is checked slow and the early path fast. CRPR removes the pessimism on the clock path shared by launch and capture.",
 [("What is CRPR?", "Clock reconvergence pessimism removal: the common part of the launch and capture clock paths cannot be both fast and slow at once, so the tool adds back the double-counted difference."),
  ("Why does a multi-corner multi-mode sign-off take so many runs?", "Each mode (functional, test, low-power) has different constraints and each corner (process, voltage, temperature, RC extraction) different delays; all combinations that can limit timing must be met.")],
 "vol13.html#statiming", ""),

("Timing and physical", 2, "What is scan and why does every digital chip have it?",
 "Every flop is replaced by a scan flop with a mux; in test mode the flops form shift registers (scan chains). The tester shifts in a state, pulses a functional clock to capture the combinational response, and shifts it out. ATPG generates patterns that detect stuck-at and transition faults with high coverage; without scan, sequential test is impractical.",
 [("What is at-speed test?", "Launch and capture at the functional clock rate to detect transition (delay) faults; uses launch-on-shift or launch-on-capture."),
  ("What is scan compression?", "On-chip decompressors and compactors let a few tester channels drive hundreds of short internal chains, cutting test time and data by 10-100&#215;.")],
 "vol12.html#scanatpg", ""),

# ------------------------------------------------------------------ CDC and reset
("CDC and reset", 1, "Why do you need a two-flop synchroniser, and what does it not fix?",
 "A flop sampling an asynchronous signal can go metastable; the second flop gives it a full cycle to resolve, making the mean time between failures astronomically long. It is correct for a <b>single bit</b> that changes slowly relative to the destination clock. It does not make <b>multi-bit</b> values coherent (bits may resolve in different cycles) and does not catch pulses shorter than a destination clock period.",
 [("How do you cross a multi-bit value?", "Gray-code it if it counts (FIFO pointers), use an asynchronous FIFO for streams, or a handshake/MUX-recirculation scheme: send a stable bus plus a synchronised valid/toggle, and sample the bus when the valid arrives."),
  ("How do you cross a single-cycle pulse from fast to slow?", "Convert it to a toggle (level change) in the source domain, synchronise the toggle, and edge-detect in the destination; or stretch it with a handshake."),
  ("How is MTBF computed?", "MTBF = e<sup>t<sub>r</sub>/&#964;</sup> / (T<sub>0</sub> &#183; f<sub>clk</sub> &#183; f<sub>data</sub>), where t<sub>r</sub> is the resolution time allowed and &#964; and T<sub>0</sub> are flop characteristics; each extra flop multiplies MTBF by e<sup>T/&#964;</sup>.")],
 "vol0.html#fifocdc", "gray4"),

("CDC and reset", 2, "Synchronous or asynchronous reset? What is 'asynchronous assert, synchronous de-assert'?",
 "Asynchronous reset acts without a clock (needed when clocks are not yet running) but its <b>release</b> near a clock edge can cause metastability and flops leaving reset in different cycles. The standard answer: assert asynchronously, release synchronously through a reset synchroniser (two flops whose D is tied high, reset asynchronously) per clock domain.",
 [("Why might different blocks leave reset on different cycles, and why does it matter?", "Different domains, or reset-tree skew; a state machine whose flops leave reset in different cycles can enter an illegal state. Sequence resets explicitly where blocks depend on each other."),
  ("Should datapath registers be reset?", "Usually not: it costs area and routing, and their values are qualified by a valid bit that is reset. Control state must be reset.")],
 "vol6.html#clkrst", "rstfix"),

("CDC and reset", 3, "How does an asynchronous FIFO generate full and empty safely?",
 "Write and read pointers are kept in binary for addressing and converted to Gray code; each Gray pointer is synchronised into the other domain with two flops. Empty (read domain) when the read Gray pointer equals the synchronised write pointer; full (write domain) when the write Gray pointer equals the synchronised read pointer with the two MSBs inverted.",
 [("Why are the flags still safe even though the synchronised pointer is stale?", "Staleness only makes the flags pessimistic: the writer sees the FIFO fuller than it is, the reader emptier, so no overflow or underflow, only a slight throughput loss."),
  ("Why do the two MSBs flip in the full test?", "In Gray code, the pointer one full wrap ahead differs from the other in its top two bits, not just the extra wrap bit as in binary.")],
 "vol0.html#fifocdc", "gray4"),

# ------------------------------------------------------------------ Low power and security
("Low power and security", 1, "Where does power go in CMOS and what are the main ways to cut it?",
 "Dynamic power &#945;&#183;C&#183;V<sup>2</sup>&#183;f (switching), short-circuit power, and leakage (subthreshold, gate). Cut dynamic power with clock gating (lower &#945;), operand isolation, lower V and f (DVFS); cut leakage with power gating (switch off domains), multi-V<sub>t</sub> cells, body bias, and retention for state that must survive.",
 [("Why is clock gating the first thing everyone does?", "The clock tree toggles every cycle and drives every flop, often 30-40% of dynamic power; gating idle registers removes it with an integrated clock-gating cell inserted by synthesis."),
  ("What does power gating require in the design?", "Power switches, isolation cells on outputs of the switched domain, retention registers or a save/restore sequence, level shifters if voltages differ, and a power controller; described in UPF.")],
 "vol11.html#lowpower", ""),

("Low power and security", 2, "What goes into a UPF file?",
 "Power domains and their elements, supply nets and ports, power switches, isolation strategies (which signals, clamp value, control), retention strategies, level shifters, and a power state table of legal supply combinations. Tools use it for synthesis, P&amp;R, power-aware simulation and checking.",
 [("Why must isolation sit between a switched-off domain and an on domain?", "Outputs of an unpowered block float; without clamps they create crowbar current and corrupt the receiving logic."),
  ("Where should isolation cells be placed?", "Usually in the always-on receiving domain (or with appropriate supplies), so they are powered while the source is off.")],
 "vol11.html#upf", ""),

("Low power and security", 2, "What is a hardware root of trust and how does secure boot work?",
 "An immutable starting point (boot ROM plus keys or key hashes in OTP/fuses) that verifies the first mutable code before running it. Each stage verifies a signature over the next with a public key whose hash is anchored in hardware, often measuring hashes into a log for attestation. Debug access is locked unless authenticated.",
 [("Why store only a hash of the public key in fuses?", "Fuses are expensive; a 256-bit hash anchors a key of any size, which is supplied with the image and checked against the hash."),
  ("What is anti-rollback?", "A monotonic version counter in fuses; firmware older than the counter is rejected, so a fixed vulnerability cannot be re-introduced by flashing an old signed image.")],
 "vol11.html#hwsec", ""),

# ------------------------------------------------------------------ Embedded and firmware
("Embedded and firmware", 1, "What does crt0 do before main()?",
 "Sets the stack pointer (and global pointer in RISC-V), copies initialised data from flash to RAM (.data), zeroes .bss, optionally sets up the trap vector and FPU, calls static constructors, then calls main and handles its return.",
 [("Why does the linker script matter here?", "It defines where .text, .data, .bss and the stack live and exports the symbols (_sidata, _sdata, _ebss...) crt0 uses for the copy and clear loops."),
  ("What breaks if .bss is not zeroed?", "C guarantees uninitialised globals start at zero; code relying on that sees garbage, typically only after a warm reset, a hard bug to find.")],
 "vol14.html#baremetal", ""),

("Embedded and firmware", 2, "What does 'volatile' do and why do memory-mapped registers need it?",
 "It tells the compiler every access has side effects: each read and write in the source happens, in order, and is not cached in a register or removed. A status register polled in a loop would otherwise be read once and the loop would spin forever.",
 [("Is volatile enough for multi-core synchronisation?", "No: it orders accesses only from the compiler's view. The hardware may reorder (RVWMO), so you need atomics and fences."),
  ("How do you order a device register write after writing a DMA descriptor in memory?", "A fence (on RISC-V, <code>fence w,o</code> or a full <code>fence</code>) between the memory write and the I/O write, so the device never sees the doorbell before the descriptor.")],
 "vol6.html#periph", ""),

("Embedded and firmware", 2, "What do OpenSBI and the SBI provide?",
 "OpenSBI is M-mode firmware that implements the Supervisor Binary Interface: the S-mode OS asks it, via ecall, for timer programming, IPIs, remote fences, console output, hart start/stop and system reset, so the kernel does not depend on each platform's M-mode details. It also sets up PMP and delegates traps to S mode.",
 [("Why delegate traps with medeleg/mideleg?", "So exceptions and interrupts the OS handles (page faults, syscalls, supervisor timer) go straight to S mode without bouncing through M-mode firmware."),
  ("What does the device tree tell the kernel?", "The hardware the OS cannot discover: memory map, harts, interrupt controller wiring, UART address and clock, timer frequency.")],
 "vol6.html#opensbi", ""),
]

from interviews_data2 import T2
T += T2
from interviews_data3 import T3
T += T3
from interviews_data4 import T4
T += T4
from interviews_data5 import T5
T += T5
from interviews_data6 import T6
T += T6
from interviews_data7 import T7
T += T7
from interviews_data8 import T8
T += T8
from interviews_data9 import T9
T += T9
from interviews_data10 import T10
T += T10
from interviews_data11 import T11
T += T11
from interviews_data12 import T12
T += T12
from interviews_data13 import T13
T += T13
