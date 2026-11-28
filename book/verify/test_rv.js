// Cross-check rv.js against LLVM's assembler and against known program results.
const RV = require("../js/rv.js"), { execSync } = require("child_process");
const cases = `add a0, a1, a2|sub s0, s1, t3|sll t0, t1, t2|slt a0, a1, a2|sltu a0, a1, a2|xor a0, a1, a2|srl a0, a1, a2|sra a0, a1, a2|or a0, a1, a2|and a0, a1, a2
addi a0, a1, -1|addi sp, sp, -16|slti a0, a1, 5|sltiu a0, a1, 1|xori a0, a1, -1|ori a0, a1, 255|andi a0, a1, 15|slli a0, a1, 3|srli a0, a1, 31|srai a0, a1, 7
lb a0, 0(a1)|lh a0, 2(a1)|lw a0, -4(sp)|lbu a0, 100(a1)|lhu a0, 2047(a1)|sb a0, 0(a1)|sh a0, -2048(a1)|sw ra, 12(sp)
lui a0, 0x12345|auipc t0, 0xfffff|jalr ra, 0(a5)|jalr zero, 8(ra)|ecall|ebreak
li a0, 5|li a0, -2048|li a0, 0x12345678|li a0, 0xdeadbeef|li a0, 4096|li t0, 0x7ff|li s1, -1
mv a0, a1|not a0, a1|neg a0, a1|seqz a0, a1|snez a0, a1|ret|nop|jr t0`.split(/[|\n]/);
let bad = 0;
for (const c of cases) {
  const mine = RV.assemble(c).items.map(i => i.word.toString(16).padStart(8, "0")).join(" ");
  const out = execSync(`echo '${c}' | llvm-mc -triple=riscv32 -show-encoding 2>&1`).toString();
  const ref = [...out.matchAll(/encoding: \[([^\]]+)\]/g)].map(m => m[1].split(",").reverse().map(b => b.replace("0x", "")).join("")).join(" ");
  if (mine !== ref) { bad++; console.log("MISMATCH", c, mine, ref); }
}
// branches and jumps with numeric pc-relative offsets
for (const [c, l] of [["beq a0, a1, 8", "beq a0, a1, .+8"], ["bne a0, a1, -4", "bne a0, a1, .-4"], ["blt a0, a1, 4094", "blt a0, a1, .+4094"],
  ["bge a0, a1, -4096", "bge a0, a1, .-4096"], ["bltu t0, t1, 16", "bltu t0, t1, .+16"], ["bgeu t0, t1, -2", "bgeu t0,t1,.-2"],
  ["jal ra, 2048", "jal ra, .+2048"], ["jal zero, -1048576", "jal zero, .-1048576"], ["jal ra, 1048574", "jal ra, .+1048574"]]) {
  const mine = RV.assemble(c).items.map(i => i.word.toString(16).padStart(8, "0")).join(" ");
  const out = execSync(`echo '${l}' | llvm-mc -triple=riscv32 -mattr=+c -show-encoding 2>&1`).toString();
  const out2 = execSync(`echo '${l}' | llvm-mc -triple=riscv32 -filetype=obj | llvm-objdump -d -M no-aliases - | tail -1`).toString();
  const ref = (out2.match(/:\s+([0-9a-f]{8})\s/) || out2.match(/:\s+((?:[0-9a-f]{2} ){4})/) || [])[1];
  const refw = ref && ref.trim().split(" ").reverse().join("");
  if (mine !== refw) { bad++; console.log("MISMATCH", c, mine, refw); }
}
// decode round trip
for (const c of cases.slice(0, 34)) {
  const w = RV.assemble(c).items[0].word, t = RV.decode(w).text, w2 = RV.assemble(t.replace(/, \+/, ", ")).items[0].word;
  if (w !== w2) { bad++; console.log("ROUNDTRIP", c, "->", t); }
}
// programs
function run(src) { const p = RV.assemble(src); if (p.errors.length) throw new Error(p.errors[0].message + " line " + p.errors[0].line); const m = new RV.Machine(p); m.run(); return m; }
let m = run(`li a0, 10\nli a1, 0\nloop: add a1, a1, a0\naddi a0, a0, -1\nbnez a0, loop\necall`);
if (m.x[11] !== 55) { bad++; console.log("sum loop", m.x[11]); }
m = run(`li a0, 10\ncall fact\necall\nfact: addi sp, sp, -8\nsw ra, 4(sp)\nsw a0, 0(sp)\nli t0, 2\nbge a0, t0, rec\nli a0, 1\naddi sp, sp, 8\nret\nrec: addi a0, a0, -1\ncall fact\nlw t1, 0(sp)\nlw ra, 4(sp)\naddi sp, sp, 8\nmv t2, a0\nli a0, 0\nmul: beqz t1, done\nadd a0, a0, t2\naddi t1, t1, -1\nj mul\ndone: ret`);
if (m.x[10] !== 3628800) { bad++; console.log("fact", m.x[10], m.reason); }
m = run(`la t0, data\nlw a0, 0(t0)\nlh a1, 4(t0)\nlbu a2, 7(t0)\nsb a2, 8(t0)\nlw a3, 8(t0)\necall\ndata: .word 0x11223344, 0x8899fffe, 0`);
if (m.x[10] !== 0x11223344 || m.x[11] !== -2 || m.x[12] !== 0x88 || m.x[13] !== 0x88) { bad++; console.log("mem", m.x[10], m.x[11], m.x[12], m.x[13]); }
// pipeline schedule sanity: sub/and/or forwarding, load-use, taken branch
m = run(`li t0, 64\nsw t0, 0(t0)\nlw t1, 0(t0)\nadd t2, t1, t1\nbeq t2, t2, skip\naddi a0, a0, 1\naddi a0, a0, 2\nskip: ecall`);
let s = RV.schedule(m.trace, { forward: true }), s2 = RV.schedule(m.trace, { forward: false });
console.log("cycles with fwd", s.cycles, "without", s2.cycles, "instr", m.trace.length);
s.rows.forEach(r => { let line = ""; for (let c = 1; c <= s.cycles; c++) line += (RV.stageAt(r, c) || ".").padEnd(4); console.log(line, r.text, "|", r.notes.join("; ")); });
console.log(bad ? bad + " FAILURES" : "all rv.js checks passed");
