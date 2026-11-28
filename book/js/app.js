/* app.js : page behaviour. Everything degrades to a readable static page without it. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  function esc(s) { return String(s).replace(/[&<>]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]; }); }
  function hex(v, n) { return (v >>> 0).toString(16).padStart(n || 8, "0"); }
  function bin(v, n) { return (v >>> 0).toString(2).padStart(n || 32, "0"); }

  // ----- contents rail: mark the chapter in view -----
  var links = $$("nav.toc a[href^='#']"), secs = links.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); });
  function mark() {
    var cur = 0, y = window.scrollY + 120;
    secs.forEach(function (s, i) { if (s && s.offsetTop <= y) cur = i; });
    links.forEach(function (a, i) { a.classList.toggle("cur", i === cur); });
  }
  window.addEventListener("scroll", mark, { passive: true }); mark();

  // ----- copy buttons -----
  $$("button.copy").forEach(function (b) {
    b.addEventListener("click", function () {
      var pre = b.closest(".codewrap").querySelector("pre");
      try { navigator.clipboard.writeText(pre.textContent).then(function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1400); }, function () { b.textContent = "Select and copy"; }); }
      catch (e) { b.textContent = "Select and copy"; }
    });
  });

  // ----- field layout per format, msb first: [name, hi, lo, css class] -----
  var LAYOUT = {
    R: [["funct7", 31, 25, "f7"], ["rs2", 24, 20, "rs2"], ["rs1", 19, 15, "rs1"], ["funct3", 14, 12, "f3"], ["rd", 11, 7, "rd"], ["opcode", 6, 0, "op"]],
    I: [["imm[11:0]", 31, 20, "imm"], ["rs1", 19, 15, "rs1"], ["funct3", 14, 12, "f3"], ["rd", 11, 7, "rd"], ["opcode", 6, 0, "op"]],
    S: [["imm[11:5]", 31, 25, "imm"], ["rs2", 24, 20, "rs2"], ["rs1", 19, 15, "rs1"], ["funct3", 14, 12, "f3"], ["imm[4:0]", 11, 7, "imm"], ["opcode", 6, 0, "op"]],
    B: [["imm[12|10:5]", 31, 25, "imm"], ["rs2", 24, 20, "rs2"], ["rs1", 19, 15, "rs1"], ["funct3", 14, 12, "f3"], ["imm[4:1|11]", 11, 7, "imm"], ["opcode", 6, 0, "op"]],
    U: [["imm[31:12]", 31, 12, "imm"], ["rd", 11, 7, "rd"], ["opcode", 6, 0, "op"]],
    J: [["imm[20|10:1|11|19:12]", 31, 12, "imm"], ["rd", 11, 7, "rd"], ["opcode", 6, 0, "op"]]
  };
  function bitsHTML(w, fmt) {
    var L = LAYOUT[fmt] || LAYOUT.I, h = '<div class="bits"><div class="grid" style="--n:32">';
    L.forEach(function (f) { h += '<div class="pos" style="grid-column:span ' + (f[1] - f[2] + 1) + '"><span>' + f[1] + "</span><span>" + (f[1] === f[2] ? "" : f[2]) + "</span></div>"; });
    L.forEach(function (f, i) { h += '<div class="fld ' + f[3] + (i === 0 ? " first" : "") + (i === L.length - 1 ? " last" : "") + '" style="grid-column:span ' + (f[1] - f[2] + 1) + '">' + f[0] + "</div>"; });
    L.forEach(function (f) { h += '<div class="val" style="grid-column:span ' + (f[1] - f[2] + 1) + '">' + bin(w, 32).slice(31 - f[1], 32 - f[2]) + "</div>"; });
    return h + "</div></div>";
  }
  function explain(d) {
    var R = RV.ABI, p = [];
    p.push("Format <b>" + d.fmt + "</b>, opcode <code>" + bin(d.opcode, 7) + "</code>.");
    if (d.fmt === "R") p.push("rd = x" + d.rd + " (" + R[d.rd] + "), rs1 = x" + d.rs1 + " (" + R[d.rs1] + "), rs2 = x" + d.rs2 + " (" + R[d.rs2] + "). funct3 and funct7 together select <b>" + d.name + "</b>.");
    if (d.fmt === "I") p.push("rd = x" + d.rd + " (" + R[d.rd] + "), rs1 = x" + d.rs1 + " (" + R[d.rs1] + "), immediate = " + d.imm + " (0x" + hex(d.imm & 0xfff, 3) + " before sign extension).");
    if (d.fmt === "S") p.push("Base rs1 = x" + d.rs1 + " (" + R[d.rs1] + "), data rs2 = x" + d.rs2 + " (" + R[d.rs2] + "), offset = " + d.imm + ", split across bits 31:25 and 11:7.");
    if (d.fmt === "B") p.push("Compares x" + d.rs1 + " (" + R[d.rs1] + ") with x" + d.rs2 + " (" + R[d.rs2] + "). Offset = " + d.imm + " bytes from this instruction; bit 0 is not stored because it is always 0.");
    if (d.fmt === "U") p.push("rd = x" + d.rd + " (" + R[d.rd] + "), upper 20 bits = 0x" + hex(d.imm >>> 12, 5) + ", so the value is 0x" + hex(d.imm) + ".");
    if (d.fmt === "J") p.push("rd = x" + d.rd + " (" + R[d.rd] + ") receives pc + 4. Offset = " + d.imm + " bytes from this instruction.");
    return p.join(" ");
  }

  // ----- tool: encoder / decoder -----
  (function () {
    var box = $("#tool-enc"); if (!box) return;
    var ia = $("#enc-asm"), ih = $("#enc-hex"), out = $("#enc-out");
    function show(w, note) {
      var d = RV.decode(w);
      out.innerHTML = '<div class="out">' + (note || "") + "<b>0x" + hex(w) + "</b> &nbsp; " + esc(d.text) + "</div>" + bitsHTML(w, d.fmt) +
        (d.name === "illegal" ? '<p class="err">These 32 bits are not an RV32I instruction.</p>' : "<p>" + explain(d) + "</p>");
    }
    function fromAsm() {
      var p = RV.assemble(ia.value);
      if (p.errors.length) { out.innerHTML = '<p class="err">' + esc(p.errors[0].message) + "</p>"; return; }
      if (!p.items.length) { out.innerHTML = '<p class="err">Type one instruction, for example: addi a0, a0, 1</p>'; return; }
      ih.value = "0x" + hex(p.items[0].word);
      show(p.items[0].word, p.items.length > 1 ? "This pseudo-instruction expands to " + p.items.length + " instructions; showing the first. " : "");
    }
    function fromHex() {
      var t = ih.value.trim().replace(/^0x/i, "").replace(/_/g, "");
      if (!/^[0-9a-f]{1,8}$/i.test(t)) { out.innerHTML = '<p class="err">Enter up to 8 hex digits, for example 00b50533</p>'; return; }
      var w = parseInt(t, 16) >>> 0; ia.value = RV.decode(w).text.replace(/, \+/, ", "); show(w);
    }
    $("#enc-go").addEventListener("click", fromAsm); $("#dec-go").addEventListener("click", fromHex);
    ia.addEventListener("keydown", function (e) { if (e.key === "Enter") fromAsm(); });
    ih.addEventListener("keydown", function (e) { if (e.key === "Enter") fromHex(); });
    $$("[data-enc]", box).forEach(function (b) { b.addEventListener("click", function () { ia.value = b.getAttribute("data-enc"); fromAsm(); }); });
    fromAsm();
  })();

  // ----- tool: number converter -----
  (function () {
    var i = $("#num-in"); if (!i) return; var out = $("#num-out");
    function go() {
      var t = i.value.trim().replace(/_/g, ""), v;
      if (/^-?\d+$/.test(t)) v = Number(t); else if (/^0x[0-9a-f]+$/i.test(t)) v = parseInt(t.slice(2), 16); else if (/^0b[01]+$/i.test(t)) v = parseInt(t.slice(2), 2);
      else { out.innerHTML = '<p class="err">Enter a decimal (-42), hex (0xFFD6) or binary (0b1010) number.</p>'; return; }
      if (v < -2147483648 || v > 4294967295) { out.innerHTML = '<p class="err">That does not fit in 32 bits.</p>'; return; }
      var w = v >>> 0, s = w | 0, b = bin(w).replace(/(.{4})(?=.)/g, "$1 ");
      var fit = s >= -2048 && s <= 2047;
      out.innerHTML = '<div class="tw"><table class="tight"><tr><th>32-bit pattern</th><td class="m">' + b + "</td></tr><tr><th>Hex</th><td class=\"m\">0x" + hex(w).toUpperCase() +
        "</td></tr><tr><th>Read as unsigned</th><td class=\"m\">" + w + "</td></tr><tr><th>Read as signed (two's complement)</th><td class=\"m\">" + s +
        "</td></tr><tr><th>Fits a 12-bit immediate?</th><td>" + (fit ? '<span class="ok">Yes</span>: one <code>addi</code> can produce it.' : '<span class="err">No</span>: needs <code>lui</code> + <code>addi</code> (upper = 0x' +
        hex(((s - ((s << 20) >> 20)) >>> 12) & 0xfffff, 5) + ", lower = " + ((s << 20) >> 20) + ").") + "</td></tr></table></div>";
    }
    i.addEventListener("input", go); go();
  })();

  // ----- tool: playground -----
  var EX = {
    sum: "# Sum the integers 1..10. Result in a1 (expect 55).\n    li   a0, 10          # counter\n    li   a1, 0           # running total\nloop:\n    add  a1, a1, a0      # total += counter\n    addi a0, a0, -1      # counter--\n    bnez a0, loop        # repeat until counter is 0\n    ecall                # stop\n",
    array: "# Find the largest element of an array. Result in a0 (expect 88).\n    la   t0, nums        # t0 = address of the array\n    li   t1, 6           # elements left\n    lw   a0, 0(t0)       # best so far = first element\nnext:\n    addi t1, t1, -1\n    beqz t1, done\n    addi t0, t0, 4       # each int is 4 bytes\n    lw   t2, 0(t0)\n    bge  a0, t2, next    # keep the old best\n    mv   a0, t2          # new best\n    j    next\ndone:\n    ecall\nnums: .word 17, 3, 88, -5, 42, 60\n",
    call: "# A function call. square_plus_one(7): result in a0 (expect 50).\n    li   a0, 7           # first argument goes in a0\n    call f               # ra = address of the next line, pc = f\n    ecall\n\nf:                       # returns a0*a0 + 1 (multiply by repeated add: RV32I has no mul)\n    mv   t0, a0          # t0 = n (loop count)\n    mv   t1, a0          # t1 = n (addend)\n    li   a0, 1           # result starts at 1\nmul:\n    add  a0, a0, t1\n    addi t0, t0, -1\n    bnez t0, mul\n    ret                  # pc = ra\n",
    fact: "# Recursive factorial: fact(5) in a0 (expect 120). Watch sp and ra.\n    li   a0, 5\n    call fact\n    ecall\n\nfact:\n    addi sp, sp, -8      # make a frame\n    sw   ra, 4(sp)       # this function calls another, so ra must be saved\n    sw   a0, 0(sp)       # n is needed after the call\n    li   t0, 2\n    bge  a0, t0, recurse\n    li   a0, 1           # fact(0) = fact(1) = 1\n    addi sp, sp, 8\n    ret\nrecurse:\n    addi a0, a0, -1\n    call fact            # a0 = fact(n-1)\n    lw   t1, 0(sp)       # t1 = n\n    lw   ra, 4(sp)\n    addi sp, sp, 8\n    mv   t2, a0          # multiply a0 = t2 * t1 by repeated addition\n    li   a0, 0\nm:  add  a0, a0, t2\n    addi t1, t1, -1\n    bnez t1, m\n    ret\n",
    hazard: "# Pipeline demo: dependencies, a load-use pair and a taken branch.\n    li   t0, 64\n    sw   t0, 0(t0)\n    lw   t1, 0(t0)       # load ...\n    add  t2, t1, t1      # ... used immediately: one stall even with forwarding\n    sub  t3, t2, t0      # needs t2 from the instruction before: forwarded\n    beq  t3, t0, skip    # 64 == 64: taken\n    addi a0, a0, 1       # wrong path\n    addi a0, a0, 2       # wrong path\nskip:\n    or   a1, t3, t2\n    ecall\n"
  };
  (function () {
    var box = $("#tool-pg"); if (!box) return;
    var src = $("#pg-src"), lst = $("#pg-lst"), regs = $("#pg-regs"), msg = $("#pg-msg"), sel = $("#pg-ex"), M = null, P = null;
    function drawRegs() {
      var h = "";
      for (var i = 0; i < 32; i++) h += '<div class="' + (M && M.lastReg === i ? "chg" : "") + '"><span>' + RV.ABI[i] + "</span>" + (M ? hex(M.x[i]) : "00000000") + "</div>";
      regs.innerHTML = h;
    }
    function drawLst() {
      if (!P) { lst.innerHTML = ""; return; }
      lst.innerHTML = P.items.map(function (it) {
        return '<div class="' + (M && !M.halted && it.pc === M.pc ? "pc" : "") + '" data-pc="' + it.pc + '"><span>' + hex(it.pc, 4) + "  " + hex(it.word) + "</span>  " + esc(it.src || "") + "</div>";
      }).join("");
      var cur = $(".pc", lst); if (cur) lst.scrollTop = Math.max(0, cur.offsetTop - lst.clientHeight / 2);
    }
    function status() {
      if (!M) return;
      var t = "pc = 0x" + hex(M.pc) + " &nbsp; instructions executed: " + M.steps;
      if (M.halted) t = '<span class="ok">Stopped</span> (' + esc(M.reason) + "). a0 = " + M.x[10] + ", a1 = " + M.x[11] + ". " + t;
      else if (M.lastMem >= 0) t += " &nbsp; last store: memory[0x" + hex(M.lastMem, 4) + "]";
      msg.innerHTML = t;
    }
    function build() {
      P = RV.assemble(src.value);
      if (P.errors.length) { M = null; msg.innerHTML = '<span class="err">Line ' + P.errors[0].line + ": " + esc(P.errors[0].message) + "</span>"; lst.innerHTML = ""; drawRegs(); return false; }
      M = new RV.Machine(P); drawLst(); drawRegs(); status(); return true;
    }
    $("#pg-asm").addEventListener("click", build);
    $("#pg-step").addEventListener("click", function () { if (!M && !build()) return; M.step(); drawLst(); drawRegs(); status(); });
    $("#pg-run").addEventListener("click", function () { if (!build()) return; var n = M.run(200000); if (!M.halted) { M.halted = true; M.reason = "stopped after " + n + " instructions: is there an ecall?"; } M.lastReg = -1; drawLst(); drawRegs(); status(); });
    sel.addEventListener("change", function () { src.value = EX[sel.value]; build(); });
    src.value = EX.sum; build();
  })();

  // ----- tool: pipeline chart -----
  (function () {
    var box = $("#tool-pipe"); if (!box) return;
    var src = $("#pipe-src"), out = $("#pipe-out"), fw = true;
    function draw() {
      var P = RV.assemble(src.value);
      if (P.errors.length) { out.innerHTML = '<p class="err">Line ' + P.errors[0].line + ": " + esc(P.errors[0].message) + "</p>"; return; }
      var M = new RV.Machine(P); M.run(40);
      var tr = M.trace.slice(0, 24), byPc = {}; P.items.forEach(function (it) { byPc[it.pc] = RV.decode(it.word).text; });
      var S = RV.schedule(tr, { forward: fw }, function (pc) { return byPc[pc] || "(nothing)"; });
      var n = Math.min(S.cycles, 60), h = '<div class="pipe"><table><tr><th style="text-align:left">instruction</th>';
      for (var c = 1; c <= n; c++) h += "<th>" + c + "</th>";
      h += "<th style=\"border:0;background:none\"></th></tr>";
      S.rows.forEach(function (r) {
        h += '<tr class="' + (r.squashed ? "sq" : "") + '"><td class="ins">' + esc(r.text) + "</td>";
        for (var c = 1; c <= n; c++) { var s = RV.stageAt(r, c); h += '<td class="' + s + '">' + s + "</td>"; }
        h += '<td class="note">' + esc(r.notes.join("; ")) + "</td></tr>";
      });
      h += "</table></div>";
      var ideal = tr.length + 4;
      out.innerHTML = '<div class="stat"><div><b>' + tr.length + "</b>instructions completed</div><div><b>" + S.cycles + "</b>cycles</div><div><b>" + (S.cycles - ideal) +
        "</b>cycles lost to hazards</div><div><b>" + ((S.cycles - 4) / tr.length).toFixed(2) + "</b>cycles per instruction</div></div>" + h;
    }
    $("#pipe-go").addEventListener("click", draw);
    $$("[data-fw]", box).forEach(function (b) { b.addEventListener("click", function () { fw = b.getAttribute("data-fw") === "1"; $$("[data-fw]", box).forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); }); draw(); }); });
    src.value = EX.hazard; draw();
  })();

  // ----- datapath: highlight the wires one instruction class uses -----
  (function () {
    var svg = $("#fig-dp"), bar = $("#dp-bar"); if (!svg || !bar) return;
    var info = $("#dp-info"), rows = $$("#dp-ctl tbody tr");
    function pick(k) {
      $$("button", bar).forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-k") === k ? "true" : "false"); });
      svg.classList.toggle("sel", !!k);
      $$("[data-on]", svg).forEach(function (el) { el.classList.toggle("on", !!k && (" " + el.getAttribute("data-on") + " ").indexOf(" " + k + " ") >= 0); });
      rows.forEach(function (r) { r.style.background = r.getAttribute("data-k") === k ? "var(--accent-soft)" : ""; });
      var b = $('button[data-k="' + k + '"]', bar); info.textContent = b ? b.getAttribute("data-info") : "";
    }
    $$("button", bar).forEach(function (b) { b.addEventListener("click", function () { pick(b.getAttribute("data-k")); }); });
    pick("");
  })();
})();
