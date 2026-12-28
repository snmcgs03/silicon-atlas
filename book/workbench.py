"""The Workbench page (playground.html): seventeen chip-design tools that run in the browser.

Yosys (YoWASP, WebAssembly) synthesises; book/wb/engine.js simulates, times and tests the netlist;
ngspice (EEcircuit engine, WebAssembly) runs circuits; netlistsvg draws schematics. No server.
"""
import json, pathlib

HERE = pathlib.Path(__file__).resolve().parent

CSS = r"""
.wb [hidden] { display: none !important; }
.wb { display: grid; grid-template-columns: 290px minmax(0, 1fr); gap: 22px; align-items: start; }
@media (max-width: 900px) { .wb { grid-template-columns: minmax(0, 1fr); } }
.wb > section, .wb > nav { min-width: 0; }
#wbRail { position: sticky; top: 74px; display: grid; gap: 14px; max-height: calc(100vh - 90px); overflow: auto; padding-right: 4px; }
#wbRail h5 { margin: 0 0 6px; font: 800 11px/1 var(--mono); letter-spacing: .12em; text-transform: uppercase; color: var(--muted); }
#wbRail button { display: block; width: 100%; text-align: left; border: 1px solid var(--rule); background: var(--surface); color: var(--ink); border-radius: 10px; padding: 9px 12px; margin: 0 0 6px; cursor: pointer; }
#wbRail button b { display: block; font: 700 14px var(--body); }
#wbRail button span { display: block; font: 12px/1.35 var(--body); color: var(--muted); margin-top: 2px; }
#wbRail button:hover { border-color: var(--accent); }
#wbRail button.on { border-color: var(--accent); box-shadow: inset 4px 0 0 var(--accent); }
@media (max-width: 900px) { #wbRail { position: static; max-height: none; display: flex; overflow-x: auto; gap: 6px; padding-bottom: 6px; } .wbg { display: flex; gap: 6px; } #wbRail h5, #wbRail button span { display: none; } #wbRail button { white-space: nowrap; width: auto; margin: 0; } }
.wbhead { display: flex; flex-wrap: wrap; gap: 12px 18px; align-items: end; justify-content: space-between; margin-bottom: 12px; }
#wbTitle { margin: 0; font: 800 28px/1.1 var(--display); }
#wbTitle span { display: block; font: 700 11px var(--mono); letter-spacing: .12em; text-transform: uppercase; color: var(--accent); margin-bottom: 4px; }
#wbDesc { margin: 4px 0 0; color: var(--muted); }
.wbctl { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.wbctl label, .wbopt label { font: 600 13px var(--body); color: var(--muted); display: inline-flex; gap: 6px; align-items: center; }
.wbctl select, .wbopt select, .wbopt input { padding: 8px 10px; border-radius: 8px; border: 1px solid var(--rule); background: var(--surface); color: var(--ink); font: 13px var(--body); }
.wbopt input { width: 84px; }
.wbopt { display: flex; flex-wrap: wrap; gap: 14px; margin: 0 0 12px; }
.wbed { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 14px; }
.wbed > div { border: 1px solid var(--rule); border-radius: 12px; overflow: hidden; background: var(--code-bg); }
.wbed textarea { display: block; width: 100%; min-height: 300px; resize: vertical; border: 0; outline: 0; padding: 14px; font: 13px/1.55 var(--mono); background: var(--code-bg); color: var(--code-ink); tab-size: 2; box-sizing: border-box; }
.wbed .small textarea { min-height: 300px; }
#wbR { margin-top: 16px; }
#wbR h4 { margin: 18px 0 8px; font: 800 15px var(--display); }
.wbkv { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 12px 0; }
.wbkv div { border: 1px solid var(--rule); border-radius: 12px; padding: 12px 14px; background: var(--surface); }
.wbkv b { display: block; font: 800 22px/1.1 var(--display); color: var(--ink); }
.wbkv b small { font-size: 12px; color: var(--muted); font-weight: 600; }
.wbkv span { font: 12px var(--body); color: var(--muted); }
.wbkv .neg b, b.neg, .neg { color: var(--warn); } b.pos { color: var(--good); }
.wbt { border-collapse: collapse; margin: 10px 0; font-size: 13.5px; width: 100%; }
.wbt th { text-align: left; font: 700 12px var(--mono); color: var(--muted); border-bottom: 2px solid var(--rule); padding: 6px 8px; }
.wbt td { border-bottom: 1px solid var(--rule); padding: 5px 8px; vertical-align: top; overflow-wrap: anywhere; font-family: var(--mono); font-size: 12.5px; }
.wbt.path td:nth-child(3), .wbt.path td:nth-child(4) { text-align: right; }
.wbnote { font-size: 13px; color: var(--muted); margin: 12px 0; max-width: 100ch; }
.wbwavew, .wbsch { overflow: auto; border: 1px solid var(--rule); border-radius: 12px; background: var(--surface); padding: 6px; margin: 10px 0; }
.wbsch svg { max-width: none; background: #fff; }
.wbsch g[id^="cell_"] { cursor: pointer; } .wbsch g.wbsel > * { stroke: #e0a030 !important; stroke-width: 3px !important; }
.wbcrumb { font: 13px var(--mono); margin: 8px 0; } .wbcrumb a { color: var(--accent); }
.wbprobe { font: 13px var(--body); padding: 8px 12px; border: 1px dashed var(--rule); border-radius: 10px; margin: 6px 0; } .wbprobe a { color: var(--accent); }
.wbfsm { background: #fff; } .wbfsm .fn { fill: #eaf7ef; stroke: #2fa86a; stroke-width: 2; } .wbfsm .fd { fill: #fdf3e0; stroke: #e0a030; stroke-width: 2.4; }
.wbfsm .fu { fill: #fdeceb; stroke: #e2503c; stroke-width: 2.4; stroke-dasharray: 5 3; } .wbfsm .fin { fill: none; stroke-width: 1.4; }
.wbfsm .fe { fill: none; stroke: #55607a; stroke-width: 1.5; } .wbfsm .fr { stroke: #111; stroke-width: 2; } .wbfsm .fah { fill: #55607a; }
.wbfsm .fs { font: 700 12px var(--mono); fill: #111; } .wbfsm .fl { font: 10.5px var(--mono); fill: #2b3550; paint-order: stroke; stroke: #fff; stroke-width: 3px; }
.wbnotes { font-size: 14px; margin: 8px 0 12px; } .wbnotes li { margin: 4px 0; }
.wbwave .wn { font: 12px var(--mono); fill: var(--ink); } .wbwave .wn.output { fill: var(--accent); } .wbwave .wn.internal { fill: var(--muted); }
.wbwave .wt { font: 10px var(--mono); fill: var(--muted); }
.wbwave .wc { fill: none; stroke: var(--muted); stroke-width: 1.2; }
.wbwave .w1 { fill: none; stroke: #2fa86a; stroke-width: 1.8; }
.wbwave .wb { fill: rgba(47, 168, 106, .10); stroke: #2fa86a; stroke-width: 1.3; }
.wbwave .wv { font: 10.5px var(--mono); fill: var(--ink); text-anchor: middle; }
.wbwave .wbad { fill: rgba(226, 80, 60, .25); stroke: #e2503c; }
.wbhist rect.pos { fill: var(--good); } .wbhist rect.neg { fill: var(--warn); } .wbhist text, .wbcurve text, .wbplot text { font: 11px var(--mono); fill: var(--muted); }
.wbcurve path { fill: none; stroke: var(--accent); stroke-width: 2.5; } .wbcurve .g { stroke: var(--rule); }
.wbcurve, .wbhist { max-width: 100%; height: auto; }
.wbplot { background: var(--surface); border: 1px solid var(--rule); border-radius: 12px; max-width: 100%; height: auto; }
.wbplot .g { stroke: var(--rule); } .wbplot .tr { fill: none; stroke-width: 2; }
.wbleg { display: flex; flex-wrap: wrap; gap: 14px; font: 12px var(--mono); margin: 8px 0; } .wbleg i { display: inline-block; width: 14px; height: 3px; margin-right: 6px; vertical-align: middle; }
.wbbar { display: inline-block; width: 120px; height: 8px; border-radius: 4px; background: linear-gradient(90deg, var(--good) var(--p), var(--rule) var(--p)); }
.wbchain div { font: 12px/2 var(--mono); margin: 6px 0; overflow-x: auto; white-space: nowrap; }
.wbchain span { border: 1px solid var(--rule); border-radius: 6px; padding: 2px 6px; background: var(--surface); }
.wblayout { display: block; max-width: 100%; width: 560px; border-radius: 12px; border: 1px solid var(--rule); margin: 12px 0; background: #0b1020; }
.wbwhy { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; margin: 26px 0 0; }
.wbwhy div { border: 1px solid var(--rule); border-radius: 12px; padding: 14px; background: var(--surface); font-size: 14px; }
.wbwhy b { display: block; font: 800 15px var(--display); margin-bottom: 4px; }
"""

def page(ctx, topbar, phero, footer, yowasp_ver):
    js_files = ["engine.js", "presets.js", "ui.js"]
    js = "\n".join((HERE / "wb" / f).read_text() for f in js_files).replace("__VER__", yowasp_ver)
    n_tools = 17
    inner = (topbar("playground.html") + phero("Workbench", "Your bench,", "in the browser",
        "Seventeen chip-design tools on one page. Sixteen run on your machine in WebAssembly and JavaScript, with no upload: "
        "synthesis, schematics with hierarchy and cross-probing to the source, an FSM viewer, FPGA mapping, simulation with waveforms and coverage, "
        "formal proof and equivalence, static timing, fault simulation, ATPG, scan, logic and memory BIST, fault diagnosis and SPICE. "
        "The seventeenth turns your design into a real SKY130 layout with OpenROAD on a build server.",
        stats=((n_tools, "tools"), ("16", "in your browser"), ("SKY130", "real layouts"), ("Yosys · ngspice · OpenROAD", "real engines")))
        + f'''<style>{CSS}</style><main class="band"><div class="band-in wb">
<nav id="wbRail" aria-label="Tools"></nav>
<section>
<div class="wbhead"><div><h2 id="wbTitle"></h2><p id="wbDesc"></p></div>
<div class="wbctl"><span id="wbEx"></span><span id="wbExS" hidden></span>
<button class="btn-gold" id="wbRun" title="Ctrl+Enter">Run &#9654;</button><span id="wbS" class="lstat"></span></div></div>
<div class="wbopt">
<label data-p="cycles">Cycles <input id="wbN" type="number" min="1" max="60" value="10"></label>
<label data-p="schem">View <select id="wbSchem"><option value="rtl">RTL blocks</option><option value="gates">Gates</option></select></label>
<label data-p="fpga">Target <select id="wbFpga"><option value="ice40">Lattice iCE40 (LUT4)</option><option value="lut6">6-input LUT (7-series class)</option></select></label>
<label data-p="scan">Chains <input id="wbChains" type="number" min="1" max="64" value="2"></label>
<label data-p="scan">Shift clock (MHz) <input id="wbShift" type="number" min="1" max="500" value="50"></label>
<label data-p="lbist">Patterns <input id="wbLb" type="number" min="32" max="20000" value="1024"></label>
<label data-p="lbist">LFSR seed <input id="wbSeed" type="number" min="1" value="1"></label>
<label data-p="march">Algorithm <select id="wbMarchX"></select></label>
<label data-p="gds">Clock period (ns) <input id="wbGdsP" type="number" min="2" max="100" step="0.5" value="10"></label>
<label data-p="gds">Core utilisation (%) <input id="wbGdsU" type="number" min="10" max="70" value="40"></label>
<label data-p="march">Words <input id="wbWords" type="number" min="8" max="256" value="16"></label>
</div>
<div class="wbed">
<div data-p="A"><div class="lbar"><b>Design</b><span>top module: <code>top</code> &#183; one clock</span></div><textarea id="wbA" spellcheck="false" aria-label="Design"></textarea></div>
<div data-p="B" hidden><div class="lbar"><b>Design B</b><span>same ports as the design</span></div><textarea id="wbB" spellcheck="false" aria-label="Design B"></textarea></div>
<div data-p="stim" class="small"><div class="lbar"><b>Stimulus</b><span>set &#183; step &#183; reset &#183; expect &#183; random &#183; repeat &#183; show</span></div><textarea id="wbStim" spellcheck="false" aria-label="Stimulus"></textarea></div>
<div data-p="sdc" class="small" hidden><div class="lbar"><b>Constraints (SDC)</b><span>create_clock &#183; set_input_delay &#183; set_output_delay &#183; set_clock_uncertainty</span></div><textarea id="wbSdc" spellcheck="false" aria-label="Constraints"></textarea></div>
<div data-p="spice" hidden><div class="lbar"><b>SPICE deck</b><span>.tran &#183; .dc &#183; .ac</span></div><textarea id="wbSpice" spellcheck="false" aria-label="SPICE"></textarea></div>
<div data-p="march" hidden><div class="lbar"><b>March algorithm</b><span>b(..) u(..) d(..) with w0 w1 r0 r1 del</span></div><textarea id="wbMarch" spellcheck="false" aria-label="March algorithm" style="min-height:120px"></textarea></div>
<div data-p="script" hidden><div class="lbar"><b>Yosys script</b><span>reads a.v and b.v</span></div><textarea id="wbScript" spellcheck="false" aria-label="Yosys script">read_verilog -sv a.v
synth -flatten -noabc -top top
stat
</textarea></div>
</div>
<div id="wbR" aria-live="polite"></div>
<div class="wbwhy">
<div><b>Private by design</b>Sixteen tools process your RTL in this tab; nothing is uploaded. Only Place &amp; route sends the design to the layout runner, and only when you press Run.</div>
<div><b>Real engines</b>Yosys does synthesis and proofs, ngspice runs circuits; the simulation, timing and test engine is open source in <code>book/wb/engine.js</code>.</div>
<div><b>Works offline</b>After the first run the engines are cached by your browser; a train or a lab without internet is fine.</div>
<div><b>Linked to the book</b>Every tool has chapters behind it: Volume 0 for logic and timing, 12 for DFT and scan, 13 for STA and ATPG inside, 9 and 22 for analog, 17 and 23 for verification and formal, 20 for test, 21 for place and route, 25 for HLS and generated RTL.</div>
</div>
</section></div></main>''' + footer())
    return ctx["page"]("Silicon Atlas · Workbench", "Seventeen chip-design tools: synthesis, schematics with cross-probing, an FSM viewer, FPGA mapping, simulation, formal, STA, ATPG, scan, BIST, diagnosis, SPICE in the browser, and a real OpenROAD RTL-to-GDSII flow on SKY130.", inner, ctx["css"], js, "playground.html")
