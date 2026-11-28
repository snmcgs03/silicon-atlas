/* rv.js : a small RV32I assembler, disassembler, simulator and pipeline scheduler.
   Runs in the browser (window.RV) and in Node (module.exports). */
(function (root) {
  "use strict";
  var ABI = ["zero","ra","sp","gp","tp","t0","t1","t2","s0","s1","a0","a1","a2","a3","a4","a5","a6","a7",
             "s2","s3","s4","s5","s6","s7","s8","s9","s10","s11","t3","t4","t5","t6"];
  var REG = {}; ABI.forEach(function (n, i) { REG[n] = i; REG["x" + i] = i; }); REG.fp = 8;

  // name: [format, opcode, funct3, funct7]
  var I = {
    lui:["U",0x37], auipc:["U",0x17], jal:["J",0x6f], jalr:["I",0x67,0],
    beq:["B",0x63,0], bne:["B",0x63,1], blt:["B",0x63,4], bge:["B",0x63,5], bltu:["B",0x63,6], bgeu:["B",0x63,7],
    lb:["L",0x03,0], lh:["L",0x03,1], lw:["L",0x03,2], lbu:["L",0x03,4], lhu:["L",0x03,5],
    sb:["S",0x23,0], sh:["S",0x23,1], sw:["S",0x23,2],
    addi:["I",0x13,0], slti:["I",0x13,2], sltiu:["I",0x13,3], xori:["I",0x13,4], ori:["I",0x13,6], andi:["I",0x13,7],
    slli:["SH",0x13,1,0x00], srli:["SH",0x13,5,0x00], srai:["SH",0x13,5,0x20],
    add:["R",0x33,0,0x00], sub:["R",0x33,0,0x20], sll:["R",0x33,1,0x00], slt:["R",0x33,2,0x00], sltu:["R",0x33,3,0x00],
    xor:["R",0x33,4,0x00], srl:["R",0x33,5,0x00], sra:["R",0x33,5,0x20], or:["R",0x33,6,0x00], and:["R",0x33,7,0x00],
    ecall:["SYS",0x73,0,0], ebreak:["SYS",0x73,0,1], fence:["FENCE",0x0f]
  };

  function AsmError(msg, line) { this.message = msg; this.line = line; }
  function reg(tok, ln) {
    var r = REG[(tok || "").toLowerCase()];
    if (r === undefined) throw new AsmError("'" + tok + "' is not a register (use x0-x31 or ABI names such as a0, sp, ra)", ln);
    return r;
  }
  function num(tok, ln) {
    var t = (tok || "").trim(), m;
    if ((m = /^'(.)'$/.exec(t))) return m[1].charCodeAt(0);
    if (/^[-+]?(0x[0-9a-f]+|0b[01]+|\d+)$/i.test(t)) {
      var neg = t[0] === "-"; t = t.replace(/^[-+]/, "");
      var v = /^0b/i.test(t) ? parseInt(t.slice(2), 2) : Number(t);
      return neg ? -v : v;
    }
    throw new AsmError("'" + tok + "' is not a number", ln);
  }
  function isNum(tok) { try { num(tok, 0); return true; } catch (e) { return false; } }
  function fits(v, bits, ln, what) {
    var lo = -Math.pow(2, bits - 1), hi = Math.pow(2, bits - 1) - 1;
    if (v < lo || v > hi) throw new AsmError(what + " " + v + " does not fit in " + bits + " signed bits (" + lo + " to " + hi + ")", ln);
    return v;
  }
  function mem(tok, ln) {           // "imm(reg)"  ->  [imm, reg]
    var m = /^(.*)\(\s*([\w]+)\s*\)$/.exec(tok || "");
    if (!m) throw new AsmError("expected offset(register), for example 8(sp)", ln);
    return [m[1].trim() === "" ? 0 : num(m[1], ln), reg(m[2], ln)];
  }

  function enc(name, a, ln, pc, labels) {
    var d = I[name], f = d[0], op = d[1], f3 = d[2] || 0, f7 = d[3] || 0, w, imm, r;
    function target(tok) {
      if (labels && labels[tok] !== undefined) return labels[tok] - pc;
      if (isNum(tok)) return num(tok, ln);
      throw new AsmError("unknown label '" + tok + "'", ln);
    }
    function need(n) { if (a.length !== n) throw new AsmError(name + " takes " + n + " operand" + (n === 1 ? "" : "s"), ln); }
    switch (f) {
      case "R": need(3); w = (f7 << 25) | (reg(a[2], ln) << 20) | (reg(a[1], ln) << 15) | (f3 << 12) | (reg(a[0], ln) << 7) | op; break;
      case "I":
        if (name === "jalr" && a.length === 2 && /\(/.test(a[1])) { r = mem(a[1], ln); a = [a[0], "x" + r[1], String(r[0])]; }
        need(3); imm = fits(num(a[2], ln), 12, ln, "immediate");
        w = ((imm & 0xfff) << 20) | (reg(a[1], ln) << 15) | (f3 << 12) | (reg(a[0], ln) << 7) | op; break;
      case "SH": need(3); imm = num(a[2], ln);
        if (imm < 0 || imm > 31) throw new AsmError("shift amount must be 0 to 31", ln);
        w = (f7 << 25) | (imm << 20) | (reg(a[1], ln) << 15) | (f3 << 12) | (reg(a[0], ln) << 7) | op; break;
      case "L": need(2); r = mem(a[1], ln); imm = fits(r[0], 12, ln, "offset");
        w = ((imm & 0xfff) << 20) | (r[1] << 15) | (f3 << 12) | (reg(a[0], ln) << 7) | op; break;
      case "S": need(2); r = mem(a[1], ln); imm = fits(r[0], 12, ln, "offset") & 0xfff;
        w = ((imm >> 5) << 25) | (reg(a[0], ln) << 20) | (r[1] << 15) | (f3 << 12) | ((imm & 31) << 7) | op; break;
      case "B": need(3); imm = fits(target(a[2]), 13, ln, "branch offset");
        if (imm & 1) throw new AsmError("branch offset must be even", ln);
        w = (((imm >> 12) & 1) << 31) | (((imm >> 5) & 0x3f) << 25) | (reg(a[1], ln) << 20) | (reg(a[0], ln) << 15) |
            (f3 << 12) | (((imm >> 1) & 0xf) << 8) | (((imm >> 11) & 1) << 7) | op; break;
      case "U": need(2); imm = num(a[1], ln);
        if (imm < 0 || imm > 0xfffff) throw new AsmError("upper immediate must be 0 to 0xfffff", ln);
        w = (imm << 12) | (reg(a[0], ln) << 7) | op; break;
      case "J":
        if (a.length === 1) a = ["ra", a[0]];
        need(2); imm = fits(target(a[1]), 21, ln, "jump offset");
        if (imm & 1) throw new AsmError("jump offset must be even", ln);
        w = (((imm >> 20) & 1) << 31) | (((imm >> 1) & 0x3ff) << 21) | (((imm >> 11) & 1) << 20) |
            (((imm >> 12) & 0xff) << 12) | (reg(a[0], ln) << 7) | op; break;
      case "SYS": need(0); w = (f7 << 20) | op; break;
      case "FENCE": w = 0x0ff0000f; break;
    }
    return w >>> 0;
  }

  // Pseudo-instructions: return a list of [name, operands] real instructions.
  function expand(name, a, ln) {
    var z = "x0";
    function hiLo(v) { v = v | 0; var lo = (v << 20) >> 20; return [((v - lo) >>> 12) & 0xfffff, lo]; }
    switch (name) {
      case "nop":  return [["addi", [z, z, "0"]]];
      case "mv":   return [["addi", [a[0], a[1], "0"]]];
      case "not":  return [["xori", [a[0], a[1], "-1"]]];
      case "neg":  return [["sub",  [a[0], z, a[1]]]];
      case "seqz": return [["sltiu",[a[0], a[1], "1"]]];
      case "snez": return [["sltu", [a[0], z, a[1]]]];
      case "sltz": return [["slt",  [a[0], a[1], z]]];
      case "sgtz": return [["slt",  [a[0], z, a[1]]]];
      case "beqz": return [["beq", [a[0], z, a[1]]]];
      case "bnez": return [["bne", [a[0], z, a[1]]]];
      case "bgez": return [["bge", [a[0], z, a[1]]]];
      case "bltz": return [["blt", [a[0], z, a[1]]]];
      case "blez": return [["bge", [z, a[0], a[1]]]];
      case "bgtz": return [["blt", [z, a[0], a[1]]]];
      case "bgt":  return [["blt", [a[1], a[0], a[2]]]];
      case "ble":  return [["bge", [a[1], a[0], a[2]]]];
      case "bgtu": return [["bltu",[a[1], a[0], a[2]]]];
      case "bleu": return [["bgeu",[a[1], a[0], a[2]]]];
      case "j":    return [["jal", [z, a[0]]]];
      case "call": return [["jal", ["ra", a[0]]]];
      case "jr":   return [["jalr",[z, a[0], "0"]]];
      case "ret":  return [["jalr",[z, "ra", "0"]]];
      case "li":
        if (a.length !== 2) throw new AsmError("li takes a register and a number", ln);
        var v = num(a[1], ln);
        if (v < -2147483648 || v > 4294967295) throw new AsmError("li value does not fit in 32 bits", ln);
        v = v | 0;
        if (v >= -2048 && v <= 2047) return [["addi", [a[0], z, String(v)]]];
        var p = hiLo(v), out = [["lui", [a[0], String(p[0])]]];
        if (p[1] !== 0) out.push(["addi", [a[0], a[0], String(p[1])]]);
        return out;
      case "la":   return [["__la_hi", a], ["__la_lo", a]];
    }
    if (name === "jalr" && a.length === 1) return [["jalr", ["ra", a[0], "0"]]];
    return null;
  }

  function assemble(src, base) {
    base = base || 0;
    var items = [], labels = {}, errors = [], pc = base;
    src.split("\n").forEach(function (raw, idx) {
      var ln = idx + 1, line = raw.replace(/(#|\/\/).*$/, "").trim(), m;
      try {
        while ((m = /^([A-Za-z_.][\w.]*):\s*/.exec(line))) {
          if (labels[m[1]] !== undefined) throw new AsmError("label '" + m[1] + "' is defined twice", ln);
          labels[m[1]] = pc; line = line.slice(m[0].length);
        }
        if (!line) return;
        var sp = line.search(/\s/), name = (sp < 0 ? line : line.slice(0, sp)).toLowerCase();
        var rest = sp < 0 ? "" : line.slice(sp).trim();
        var args = rest === "" ? [] : rest.split(",").map(function (s) { return s.trim(); });
        if (name === ".word") { args.forEach(function (t) { items.push({ pc: pc, ln: ln, src: raw.trim(), word: num(t, ln) >>> 0 }); pc += 4; }); return; }
        if (name[0] === ".") return;                       // other directives are accepted and ignored
        var list = expand(name, args, ln) || (I[name] ? [[name, args]] : null);
        if (!list) throw new AsmError("unknown instruction '" + name + "'", ln);
        list.forEach(function (it, k) { items.push({ pc: pc, ln: ln, src: k === 0 ? raw.trim() : "", name: it[0], args: it[1] }); pc += 4; });
      } catch (e) { if (e instanceof AsmError) errors.push(e); else throw e; }
    });
    items.forEach(function (it) {
      if (it.word !== undefined) return;
      try {
        if (it.name === "__la_hi" || it.name === "__la_lo") {
          var t = labels[it.args[1]];
          if (t === undefined) throw new AsmError("unknown label '" + it.args[1] + "'", it.ln);
          var anchor = it.name === "__la_hi" ? it.pc : it.pc - 4, off = (t - anchor) | 0, lo = (off << 20) >> 20;
          it.word = it.name === "__la_hi" ? enc("auipc", [it.args[0], String(((off - lo) >>> 12) & 0xfffff)], it.ln, it.pc, labels)
                                          : enc("addi", [it.args[0], it.args[0], String(lo)], it.ln, it.pc, labels);
        } else it.word = enc(it.name, it.args.slice(), it.ln, it.pc, labels);
      } catch (e) { if (e instanceof AsmError) { errors.push(e); it.word = 0x13; } else throw e; }
    });
    return { items: items, labels: labels, errors: errors, base: base, end: pc };
  }

  // ---------- decode ----------
  function sx(v, bits) { return (v << (32 - bits)) >> (32 - bits); }
  function decode(w) {
    w = w >>> 0;
    var op = w & 0x7f, rd = (w >>> 7) & 31, f3 = (w >>> 12) & 7, rs1 = (w >>> 15) & 31, rs2 = (w >>> 20) & 31, f7 = w >>> 25;
    var d = { word: w, opcode: op, rd: rd, funct3: f3, rs1: rs1, rs2: rs2, funct7: f7, fmt: "?", name: "illegal", imm: 0, uses: [], writes: 0 };
    var x = function (r) { return ABI[r]; }, k;
    function find(fmt, f7m) { for (k in I) if (I[k][0] === fmt && I[k][1] === op && I[k][2] === f3 && (f7m === undefined || I[k][3] === f7m)) return k; return null; }
    switch (op) {
      case 0x33: d.fmt = "R"; d.name = find("R", f7) || "illegal"; d.uses = [rs1, rs2]; d.writes = rd;
        d.text = d.name + " " + x(rd) + ", " + x(rs1) + ", " + x(rs2); break;
      case 0x13: d.fmt = "I"; d.imm = sx(w >>> 20, 12); d.uses = [rs1]; d.writes = rd;
        if (f3 === 1 || f3 === 5) { d.name = find("SH", f7) || "illegal"; d.imm = rs2; }
        else d.name = find("I");
        d.text = d.name + " " + x(rd) + ", " + x(rs1) + ", " + d.imm; break;
      case 0x03: d.fmt = "I"; d.imm = sx(w >>> 20, 12); d.name = find("L") || "illegal"; d.uses = [rs1]; d.writes = rd; d.load = true;
        d.text = d.name + " " + x(rd) + ", " + d.imm + "(" + x(rs1) + ")"; break;
      case 0x67: d.fmt = "I"; d.imm = sx(w >>> 20, 12); d.name = f3 === 0 ? "jalr" : "illegal"; d.uses = [rs1]; d.writes = rd;
        d.text = "jalr " + x(rd) + ", " + d.imm + "(" + x(rs1) + ")"; break;
      case 0x23: d.fmt = "S"; d.imm = sx((f7 << 5) | rd, 12); d.name = find("S") || "illegal"; d.uses = [rs1, rs2]; d.store = true;
        d.text = d.name + " " + x(rs2) + ", " + d.imm + "(" + x(rs1) + ")"; break;
      case 0x63: d.fmt = "B"; d.name = find("B") || "illegal"; d.uses = [rs1, rs2];
        d.imm = sx(((w >>> 31) << 12) | (((w >>> 7) & 1) << 11) | (((w >>> 25) & 0x3f) << 5) | (((w >>> 8) & 0xf) << 1), 13);
        d.text = d.name + " " + x(rs1) + ", " + x(rs2) + ", " + (d.imm >= 0 ? "+" : "") + d.imm; break;
      case 0x37: case 0x17: d.fmt = "U"; d.name = op === 0x37 ? "lui" : "auipc"; d.imm = (w & 0xfffff000) | 0; d.writes = rd;
        d.text = d.name + " " + x(rd) + ", 0x" + (w >>> 12).toString(16); break;
      case 0x6f: d.fmt = "J"; d.name = "jal"; d.writes = rd;
        d.imm = sx(((w >>> 31) << 20) | (((w >>> 12) & 0xff) << 12) | (((w >>> 20) & 1) << 11) | (((w >>> 21) & 0x3ff) << 1), 21);
        d.text = "jal " + x(rd) + ", " + (d.imm >= 0 ? "+" : "") + d.imm; break;
      case 0x73: d.fmt = "I"; if (w === 0x73) d.name = "ecall"; else if (w === 0x100073) d.name = "ebreak"; d.text = d.name; break;
      case 0x0f: d.fmt = "I"; d.name = "fence"; d.text = "fence"; break;
    }
    if (d.name === "illegal") { d.text = "illegal"; d.uses = []; d.writes = 0; }
    if (!d.name) { d.name = "illegal"; d.text = "illegal"; }
    d.uses = d.uses.filter(function (r, i, arr) { return r !== 0 && arr.indexOf(r) === i; });
    return d;
  }

  // ---------- simulate ----------
  function Machine(prog, memBytes) {
    this.size = memBytes || 65536;
    this.mem = new Uint8Array(this.size);
    this.x = new Int32Array(32);
    this.base = prog.base; this.end = prog.end; this.pc = prog.base;
    this.halted = false; this.reason = ""; this.steps = 0; this.trace = [];
    this.lastReg = -1; this.lastMem = -1;
    var m = this;
    prog.items.forEach(function (it) { m.write(it.pc, it.word, 4); });
    this.x[2] = this.size;                               // sp starts at the top of memory
    this.lastMem = -1;
  }
  Machine.prototype.read = function (a, n) {
    a = a >>> 0; if (a + n > this.size) throw new Error("load from address 0x" + a.toString(16) + " is outside the " + this.size + "-byte memory");
    var v = 0; for (var i = 0; i < n; i++) v |= this.mem[a + i] << (8 * i); return v;
  };
  Machine.prototype.write = function (a, v, n) {
    a = a >>> 0; if (a + n > this.size) throw new Error("store to address 0x" + a.toString(16) + " is outside the " + this.size + "-byte memory");
    for (var i = 0; i < n; i++) this.mem[a + i] = (v >>> (8 * i)) & 0xff; this.lastMem = a;
  };
  Machine.prototype.step = function () {
    if (this.halted) return false;
    var pc = this.pc, x = this.x;
    if (pc < this.base || pc >= this.end) { this.halted = true; this.reason = "pc left the program (0x" + (pc >>> 0).toString(16) + ")"; return false; }
    var w = this.read(pc, 4) >>> 0, d = decode(w), a = x[d.rs1], b = x[d.rs2], imm = d.imm, next = pc + 4, res, wr = false, taken = false;
    this.lastReg = -1; this.lastMem = -1;
    try {
      switch (d.name) {
        case "add": res = a + b; wr = true; break;      case "sub": res = a - b; wr = true; break;
        case "sll": res = a << (b & 31); wr = true; break; case "srl": res = a >>> (b & 31); wr = true; break;
        case "sra": res = a >> (b & 31); wr = true; break; case "slt": res = a < b ? 1 : 0; wr = true; break;
        case "sltu": res = (a >>> 0) < (b >>> 0) ? 1 : 0; wr = true; break;
        case "xor": res = a ^ b; wr = true; break; case "or": res = a | b; wr = true; break; case "and": res = a & b; wr = true; break;
        case "addi": res = a + imm; wr = true; break;   case "slti": res = a < imm ? 1 : 0; wr = true; break;
        case "sltiu": res = (a >>> 0) < (imm >>> 0) ? 1 : 0; wr = true; break;
        case "xori": res = a ^ imm; wr = true; break; case "ori": res = a | imm; wr = true; break; case "andi": res = a & imm; wr = true; break;
        case "slli": res = a << imm; wr = true; break; case "srli": res = a >>> imm; wr = true; break; case "srai": res = a >> imm; wr = true; break;
        case "lui": res = imm; wr = true; break;        case "auipc": res = pc + imm; wr = true; break;
        case "jal": res = pc + 4; wr = true; next = pc + imm; taken = true; break;
        case "jalr": res = pc + 4; wr = true; next = (a + imm) & ~1; taken = true; break;
        case "beq": taken = a === b; break; case "bne": taken = a !== b; break;
        case "blt": taken = a < b; break;   case "bge": taken = a >= b; break;
        case "bltu": taken = (a >>> 0) < (b >>> 0); break; case "bgeu": taken = (a >>> 0) >= (b >>> 0); break;
        case "lb": res = (this.read(a + imm, 1) << 24) >> 24; wr = true; break;
        case "lh": res = (this.read(a + imm, 2) << 16) >> 16; wr = true; break;
        case "lw": res = this.read(a + imm, 4); wr = true; break;
        case "lbu": res = this.read(a + imm, 1); wr = true; break;
        case "lhu": res = this.read(a + imm, 2); wr = true; break;
        case "sb": this.write(a + imm, b, 1); break; case "sh": this.write(a + imm, b, 2); break; case "sw": this.write(a + imm, b, 4); break;
        case "fence": break;
        case "ecall": this.halted = true; this.reason = "ecall: program finished"; break;
        case "ebreak": this.halted = true; this.reason = "ebreak: breakpoint"; break;
        default: this.halted = true; this.reason = "illegal instruction 0x" + w.toString(16).padStart(8, "0") + " at pc 0x" + pc.toString(16); return false;
      }
    } catch (e) { this.halted = true; this.reason = e.message; return false; }
    if (d.fmt === "B" && taken) next = pc + imm;
    if (wr && d.rd !== 0) { x[d.rd] = res | 0; this.lastReg = d.rd; }
    this.trace.push({ pc: pc, d: d, taken: taken });
    this.pc = next | 0; this.steps++;
    return !this.halted;
  };
  Machine.prototype.run = function (max) { var n = 0; while (n < (max || 100000) && this.step()) n++; return n; };

  // ---------- pipeline timing ----------
  // Given the executed instruction trace, place each instruction in the five stages.
  // opts.forward: forwarding paths present. Branches and jumps resolve in EX.
  function schedule(trace, opts, fetchAt) {
    var fw = opts.forward, rows = [], lastWriter = {}, prev = null;
    trace.forEach(function (t) {
      var r = { text: t.d.text, pc: t.pc, notes: [], squashed: false };
      r.IF = prev ? (prev.redirect ? prev.EX + 1 : prev.IDs) : 1;
      r.IDs = Math.max(r.IF + 1, prev && !prev.redirect ? prev.IDe + 1 : 0);
      var need = r.IDs;
      t.d.uses.forEach(function (reg) {
        var p = lastWriter[reg]; if (!p) return;
        if (fw) { if (p.load && p.MEM > need) { need = p.MEM; r.notes.push("load-use stall on " + ABI[reg]); } }
        else if (p.WB > need) { need = p.WB; r.notes.push("waits for " + ABI[reg] + " to be written"); }
      });
      r.IDe = need; r.EX = r.IDe + 1; r.MEM = r.EX + 1; r.WB = r.MEM + 1;
      if (fw) t.d.uses.forEach(function (reg) {
        var p = lastWriter[reg]; if (!p) return;
        if (r.EX === p.MEM && !p.load) r.notes.push(ABI[reg] + " forwarded from EX/MEM");
        else if (r.EX === p.WB) r.notes.push(ABI[reg] + " forwarded from MEM/WB");
      });
      r.load = !!t.d.load;
      r.redirect = t.taken;
      rows.push(r);
      if (t.taken) {                                    // two wrong-path fetches get squashed
        var a1 = { text: fetchAt ? fetchAt(t.pc + 4) : "", squashed: true, IF: r.IDs, IDs: r.EX, IDe: r.EX, kill: r.EX + 1, notes: ["flushed"] };
        var a2 = { text: fetchAt ? fetchAt(t.pc + 8) : "", squashed: true, IF: r.EX, IDs: r.EX + 1, IDe: r.EX, kill: r.EX + 1, notes: ["flushed"] };
        rows.push(a1, a2);
      }
      if (t.d.writes) lastWriter[t.d.writes] = r;
      prev = r;
    });
    var total = 0; rows.forEach(function (r) { if (!r.squashed) total = Math.max(total, r.WB); });
    return { rows: rows, cycles: total };
  }
  function stageAt(r, c) {
    if (r.squashed) { if (c < r.IF || c >= r.kill) return ""; return c < r.IDs ? "IF" : "ID"; }
    if (c < r.IF || c > r.WB) return "";
    if (c < r.IDs) return "IF"; if (c <= r.IDe) return "ID";
    return c === r.EX ? "EX" : c === r.MEM ? "MEM" : "WB";
  }

  var api = { ABI: ABI, REG: REG, assemble: assemble, decode: decode, Machine: Machine, schedule: schedule, stageAt: stageAt, INSTR: I };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.RV = api;
})(typeof window !== "undefined" ? window : this);
