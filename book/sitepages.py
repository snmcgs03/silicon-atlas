"""The platform pages around the book: Start here, Tracks, Lab, Interviews, Workbench.

build(ctx) returns {filename: html}. ctx carries page(), css, the volumes (with their tables of
contents, to resolve and check every chapter link), the repository root and the evidence files.
Every chapter link and every lab id used here is checked; a dangling one stops the build.
"""
import html, json, pathlib, re
import lab, interviews_data

GH = "https://github.com/snmcgs03/silicon-atlas"
YOWASP_VER = "0.71.188-dev.1267"
E = html.escape

NAV = [("index.html", "Book"), ("learn.html", "Lessons"), ("tracks.html", "Routes"), ("lab.html", "Proving Ground"), ("interviews.html", "Interview Room"),
       ("playground.html", "Workbench"), ("start.html", "Legend"), ("me.html", "My Atlas")]

def topbar(active):
    links = "".join(f'<a href="{h}"{" class=on" if h == active else ""}>{t}</a>' for h, t in NAV)
    return (f'<div class="topbar"><a class="mark" href="index.html">Silicon Atlas</a><nav>{links}'
            f'<a href="{GH}" target="_blank" rel="noopener" class="gh" aria-label="Source on GitHub" title="Source on GitHub">GitHub &#8599;</a></nav>'
            f'<button class="ksearch" type="button" aria-label="Search everything"><span>Search</span><kbd>Ctrl K</kbd></button>'
            f'<a class="btn-gold tstart" href="start.html">Start &#8594;</a></div>' + KSEARCH)

KSEARCH = r"""<div class="kpal" hidden><div class="kbox"><input type="search" placeholder="Search lessons, chapters, problems, interview questions" aria-label="Search everything"><ol></ol><p class="khelp">&#8593;&#8595; to move &#183; Enter to open &#183; Esc to close</p></div></div>
<script>(function(){const pal=document.querySelector('.kpal'),inp=pal.querySelector('input'),ol=pal.querySelector('ol');let idx=null,cur=0,hits=[];
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function load(){if(idx)return;try{idx=await (await fetch('search.json')).json();}catch(e){idx=[];}}
function open(){pal.hidden=false;inp.value='';inp.focus();load().then(draw);}function close(){pal.hidden=true;}
function draw(){const q=inp.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
hits=(idx||[]).filter(e=>q.every(w=>(e[1]+' '+e[3]).toLowerCase().includes(w))).slice(0,40);cur=0;
ol.innerHTML=hits.map((e,i)=>'<li class="'+(i?'':'on')+'"><a href="'+e[2]+'"><span class="kt">'+esc(e[0])+'</span><b>'+esc(e[1])+'</b><i>'+esc(e[3])+'</i></a></li>').join('')||(q.length?'<li class="none">No match</li>':'');}
document.querySelector('.ksearch').onclick=open;inp.oninput=draw;pal.onclick=e=>{if(e.target===pal)close();};
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();pal.hidden?open():close();}
else if(!pal.hidden){if(e.key==='Escape')close();else if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();cur=Math.max(0,Math.min(hits.length-1,cur+(e.key==='ArrowDown'?1:-1)));[...ol.children].forEach((l,i)=>l.classList.toggle('on',i===cur));ol.children[cur]&&ol.children[cur].scrollIntoView({block:'nearest'});}
else if(e.key==='Enter'&&hits[cur]){location.href=hits[cur][2];close();}}});})();</script>"""

def footer():
    return (f'<footer class="foot navy-bg"><p><b>Silicon Atlas</b> &#169; 2026 Shashank Nadig M. '
            f'Text and figures: CC BY-SA 4.0. RTL, software and tools: Apache-2.0. '
            f'Proving Ground grading runs <a href="https://yowasp.org/" style="color:#c9b8ff">YoWASP Yosys</a> (ISC licence) in your browser. '
            f'Source: <a href="{GH}" style="color:#c9b8ff">github.com/snmcgs03/silicon-atlas</a>.</p></footer>')

def phero(kicker, title, accent, lead, stats=(), ctas=""):
    st = "".join(f'<div><b>{E(str(a))}</b><span>{E(b)}</span></div>' for a, b in stats)
    return (f'<header class="hero phero navy-bg on-navy"><div class="hero-in one">'
            f'<div><span class="pillk">{kicker}</span><h1><span class="g1">{title}</span><span class="g2">{accent}</span></h1>'
            f'<p class="tag">{lead}</p>{f"<div class=pstats>{st}</div>" if st else ""}{ctas}</div></div></header>')

# ----------------------------------------------------------------------------- chapter registry
class Reg:
    def __init__(self, vols):
        self.ch = {}            # "vol0.html#combo" -> (vol n, title)
        self.vol = {}           # n -> [(href, title)]
        self.vtitle = {}
        for v in vols:
            if v.get("empty"): continue
            self.vtitle[v["n"]] = v["title"]
            self.vol[v["n"]] = []
            for t in v["toc"]:
                if t[0] == "ch":
                    h = f'vol{v["n"]}.html#{t[1]}'
                    self.ch[h] = (v["n"], t[2]); self.vol[v["n"]].append((h, t[2]))
        self.problems = []
    def title(self, href):
        if href not in self.ch:
            self.problems.append(f"platform: chapter link {href} does not exist"); return href
        return self.ch[href][1]

# ----------------------------------------------------------------------------- lessons
SKIP_LESSON = {"Check yourself"}
DOMAINS = [("Foundations", "From one transistor to a computer", [0]), ("ISA and cores", "RISC-V, assembly, pipelines, privilege", [1, 2, 3]),
           ("Microarchitecture", "Performance, OoO, verification at scale", [4]), ("Architecture and performance", "Workloads, analytic models, gem5, SystemC/TLM, design-space exploration, NoCs", [28]), ("Design verification", "SystemVerilog, UVM, formal proofs, equivalence, protocol compliance", [17, 23]), ("Multi-core and SoC", "Coherence, buses, devices, boot, sign-off", [5, 6]),
           ("DSP and accelerators", "Signal processing, GPU, NPU, TPU", [7, 8]), ("Analog and interfaces", "Analog, converters, PLLs, SerDes, PCIe, DDR", [9, 22, 10]), ("Protocols", "AMBA, serial buses, USB, Ethernet, PCIe, DDR, MIPI", [18]),
           ("Power, security, safety", "UPF, power and thermal sign-off, packaging, cryptography, functional safety", [11, 29, 24, 30]), ("Physical design and EDA", "RTL to GDS in depth and the algorithms inside", [12, 21, 13]), ("Static timing analysis", "Delays, checks, SDC, variation, closure, sign-off", [19]), ("Design for test", "Scan, ATPG, compression, BIST, JTAG, diagnosis", [20]),
           ("Above RTL", "HLS, Google XLS and DSLX, Chisel, generators, cocotb, a laptop lab", [25]), ("Software and the frontier", "Firmware, Linux on the SoC, drivers, AIA, IOMMU; emerging hardware", [14, 31, 15]), ("Silicon to product", "PDKs, cell libraries, memory compilers, IP; emulation, bring-up, characterisation, qualification", [27, 26]), ("Practice and review", "RTL quality, tape-out, specs, schedules, economics, business, review", [32, 16])]

def lessons(vols):
    """Every section of every chapter is a lesson: (vol, chapter id, chapter title, lesson id, lesson title)."""
    out = []
    for v in vols:
        if v.get("empty") or "html" not in v: continue
        for m in re.finditer(r'<section class="ch" id="([^"]+)"><h2><span class="num">\d+</span>(.*?)</h2>(.*?)(?=<section class="ch"|</main>)', v["html"], re.S):
            cid, ctitle, body = m.group(1), re.sub("<[^>]+>", "", m.group(2)), m.group(3)
            if cid.endswith("-sources"): continue
            for h in re.finditer(r'<h3 id="([^"]+)">(.*?)</h3>', body, re.S):
                lt = html.unescape(re.sub("<[^>]+>", "", h.group(2))).strip()
                if lt in SKIP_LESSON: continue
                out.append((v["n"], cid, html.unescape(ctitle), h.group(1), lt))
    return out

def page_learn(ctx, reg):
    L = lessons(ctx["vols"])
    by = {}
    for n, cid, ct, lid, lt in L: by.setdefault(n, {}).setdefault((cid, ct), []).append((lid, lt))
    doms = []
    for name, sub, vs in DOMAINS:
        cnt = sum(len(x) for n in vs for x in by.get(n, {}).values())
        vols_h = []
        for n in vs:
            chs = "".join(f'<details class="lch"><summary><a href="vol{n}.html#{cid}">{E(ct)}</a><span>{len(ls)}</span></summary><ol>'
                          + "".join(f'<li><a href="vol{n}.html#{lid}">{E(lt)}</a></li>' for lid, lt in ls) + "</ol></details>"
                          for (cid, ct), ls in by.get(n, {}).items())
            vols_h.append(f'<h4>Volume {n}: {E(reg.vtitle.get(n, ""))}</h4>{chs}')
        doms.append(f'<section class="dom" id="d{DOMAINS.index((name, sub, vs))}"><div class="domh"><h2>{E(name)}</h2><p>{E(sub)}</p><b>{cnt} lessons</b></div>{"".join(vols_h)}</section>')
    cards = "".join(f'<a href="#d{i}"><b>{E(n)}</b><span>{E(s)}</span><i>{sum(len(x) for v in vs for x in by.get(v, {}).values())} lessons</i></a>' for i, (n, s, vs) in enumerate(DOMAINS))
    inner = (topbar("learn.html") + phero("Lessons", "Every", "lesson",
             "Each chapter of the book is split into lessons: one idea, one section, linked directly. Open a domain, pick a chapter, jump to the lesson.",
             [(len(L), "lessons"), (ctx["stats"]["chapters"], "chapters"), (len(DOMAINS), "domains")])
             + f'<main class="band"><div class="band-in"><div class="domcards">{cards}</div>{"".join(doms)}</div></main>' + footer())
    ctx["n_lessons"] = len(L)
    return ctx["page"]("Silicon Atlas · Lessons", "Every lesson in Silicon Atlas, by domain: foundations, ISA, microarchitecture, SoC, DSP, analog, power, physical design, software.", inner, ctx["css"], "", "learn.html"), L

def search_index(ctx, L):
    out = [["Lesson", lt, f"vol{n}.html#{lid}", ct] for n, cid, ct, lid, lt in L]
    for v in ctx["vols"]:
        if v.get("empty"): continue
        out += [["Chapter", t[2], f'vol{v["n"]}.html#{t[1]}', f'Volume {v["n"]}: {v["title"]}'] for t in v["toc"] if t[0] == "ch"]
    out += [["Proving Ground", p["title"], f'lab.html#{p["id"]}', f'{p["kindl"]} · {p["track"]} · {p["area"]}'] for p in lab.all_exports()]
    out += [["Interview", re.sub("<[^>]+>", "", t[2]), f"interviews.html#q{i + 1}", t[0]] for i, t in enumerate(interviews_data.T)]
    out += [["Route", t["name"], f'tracks.html#{t["id"]}', t["out"]] for t in TRACKS]
    return json.dumps(out, separators=(",", ":"))

# ----------------------------------------------------------------------------- tracks
# step kinds: ("ch", href) ("vol", n) ("lab", id) ("labarea", track, area) ("iv", track) ("run", cmd, what)
TRACKS = [
 dict(id="rtl", name="RTL design", col="#8f6cf5", who="Students, freshers, and engineers moving into front-end design",
      out="Write synthesisable SystemVerilog for datapaths, FSMs, FIFOs and arbiters that is correct by proof, and know what it costs in gates and timing.",
      mods=[("RTL that survives the flow (Volume 32)", [("ch", "vol32.html#rtlrules"), ("ch", "vol32.html#lintflow"), ("run", "verilator --lint-only -Wall examples/lint/bad.sv", "six classic mistakes, found")]),
            ("Logic and gates", [("ch", "vol0.html#boolean"), ("ch", "vol0.html#combo"), ("ch", "vol0.html#arith"), ("labarea", "RTL design", "Combinational")]),
            ("State", [("ch", "vol0.html#seq"), ("ch", "vol0.html#fsm"), ("ch", "vol0.html#hdl"), ("labarea", "RTL design", "Sequential"), ("labarea", "RTL design", "FSM")]),
            ("Building blocks", [("ch", "vol0.html#memories"), ("ch", "vol0.html#fifocdc"), ("labarea", "RTL design", "FIFOs and arbiters")]),
            ("Timing and cost", [("ch", "vol0.html#timing"), ("ch", "vol4.html#ppa"), ("labarea", "RTL design", "Optimise")]),
            ("Capstone: a computer from the parts", [("ch", "vol0.html#computer"), ("ch", "vol1.html#single-cycle"), ("run", "bash tests/run_vol0.sh", "lint and test every Volume 0 block")]),
            ("Above RTL: HLS and generators (Volume 25)", [("vol", 25), ("labarea", "HLS", "DSLX to RTL"), ("run", "cd examples/above_rtl && bash run_xls.sh crc32.x crc32_byte", "DSLX to Verilog with Google XLS")]),
            ("Interview", [("iv", "RTL design"), ("iv", "CDC and reset"), ("iv", "HLS and generators")])]),
 dict(id="dv", name="Design verification", col="#22b8cf", who="Verification engineers, and designers who want to verify their own RTL",
      out="Plan, build and close verification: directed and random tests, scoreboards, assertions, formal proofs, coverage and sign-off.",
      mods=[("Foundations", [("ch", "vol0.html#dvbasics"), ("ch", "vol1.html#verification"), ("ch", "vol17.html#dvwhy"), ("ch", "vol17.html#dvstrategy")]),
            ("SystemVerilog for verification", [("ch", "vol17.html#dvtypes"), ("ch", "vol17.html#dvoop"), ("ch", "vol17.html#dvthreads"), ("ch", "vol17.html#dvrand"), ("ch", "vol17.html#dvcov")]),
            ("Testbenches and UVM (Volume 17)", [("ch", "vol17.html#dvlayered"), ("ch", "vol17.html#dvuvm"), ("ch", "vol17.html#dvuvmseq"), ("ch", "vol17.html#dvral"), ("ch", "vol17.html#dvdpi")]),
            ("Assertions and formal", [("ch", "vol17.html#dvsva"), ("ch", "vol17.html#dvformal"), ("ch", "vol4.html#formalfv"), ("ch", "vol13.html#formal"), ("labarea", "Verification", "Assertions"), ("labarea", "Verification", "Protocol checkers")]),
            ("Testbenches and UVM", [("ch", "vol4.html#vtools"), ("ch", "vol4.html#uvmenv"), ("ch", "vol4.html#verify2")]),
            ("Processors", [("ch", "vol4.html#archtest"), ("ch", "vol4.html#riscvdv"), ("run", "bash tests/run_cosim.sh", "lock-step co-simulation against Spike")]),
            ("Python test benches", [("ch", "vol17.html#cocotb"), ("ch", "vol25.html#genverify"), ("run", "cd examples/above_rtl && python3 test_crc32.py", "cocotb against a Python golden model")]),
            ("SoC and sign-off", [("ch", "vol17.html#dvsoc"), ("ch", "vol6.html#socverify"), ("ch", "vol6.html#signoff"), ("ch", "vol4.html#vplan"), ("ch", "vol17.html#dvclose")]),
            ("Formal and compliance (Volume 23)", [("ch", "vol23.html#fvbasics"), ("ch", "vol23.html#fvprops"), ("ch", "vol23.html#fvconv"), ("ch", "vol23.html#fvequiv"), ("ch", "vol23.html#fvapps"), ("ch", "vol23.html#fvcdc"), ("ch", "vol23.html#fvsignoff"), ("ch", "vol23.html#pcomply"), ("ch", "vol23.html#paxirules")]),
            ("Interview", [("iv", "Verification")])]),
 dict(id="arch", name="Computer architecture", col="#f5a524", who="Architecture students and engineers designing or evaluating CPUs",
      out="Understand a RISC-V CPU from ISA to out-of-order core and multi-core memory system, with the numbers to argue each choice.",
      mods=[("The ISA", [("ch", "vol1.html#processor"), ("ch", "vol1.html#formats"), ("ch", "vol1.html#instructions"), ("ch", "vol1.html#assembly"), ("ch", "vol1.html#functions")]),
            ("A core", [("ch", "vol1.html#single-cycle"), ("ch", "vol1.html#pipeline"), ("ch", "vol1.html#traps"), ("labarea", "Architecture", "RISC-V datapath")]),
            ("Privilege and memory", [("ch", "vol3.html#privmodes"), ("ch", "vol3.html#vm"), ("ch", "vol3.html#interrupts")]),
            ("Performance", [("ch", "vol4.html#pipevariants"), ("ch", "vol4.html#bpred"), ("ch", "vol4.html#caches"), ("ch", "vol4.html#superscalar"), ("ch", "vol4.html#ooo")]),
            ("Interrupts and I/O for large systems", [("ch", "vol31.html#aiaint"), ("ch", "vol31.html#riommu")]),
            ("Many cores", [("ch", "vol5.html#coherence"), ("ch", "vol5.html#consistency"), ("ch", "vol5.html#locks")]),
            ("Deciding with models (Volume 28)", [("ch", "vol28.html#archflow"), ("ch", "vol28.html#analytic"), ("ch", "vol28.html#perfmodel"), ("ch", "vol28.html#perfval"), ("labarea", "SoC", "Performance"), ("run", "python3 examples/perf/cachesim.py", "a trace-driven cache model")]),
            ("Interview", [("iv", "Architecture")])]),
 dict(id="soc", name="SoC integration", col="#36c28a", who="SoC designers, integrators and leads",
      out="Assemble, configure, boot and sign off a multi-core SoC: buses, interrupts, peripherals, boot, debug, clocks, and the generator that ties every view together.",
      mods=[("The system", [("ch", "vol6.html#socarch"), ("ch", "vol6.html#buses"), ("labarea", "Protocols", "Handshakes"), ("labarea", "Protocols", "AMBA")]),
            ("Memory system", [("ch", "vol6.html#storebuf"), ("ch", "vol6.html#l2dir"), ("ch", "vol6.html#dramaxi"), ("ch", "vol6.html#dmaio")]),
            ("Devices and boot", [("ch", "vol6.html#plic"), ("ch", "vol6.html#periph"), ("ch", "vol6.html#bootflow"), ("ch", "vol6.html#jtagdebug"), ("ch", "vol6.html#opensbi")]),
            ("Production", [("ch", "vol6.html#clkrst"), ("ch", "vol6.html#regmap"), ("ch", "vol6.html#socgen"), ("ch", "vol6.html#soclead"), ("ch", "vol6.html#signoff")]),
            ("Networks-on-chip (Volume 28)", [("ch", "vol28.html#nocbasics"), ("ch", "vol28.html#nocrouter"), ("ch", "vol28.html#nocdeadlock"), ("labarea", "SoC", "Networks-on-chip")]),
            ("Silicon to product (Volumes 26, 27)", [("vol", 27), ("vol", 26), ("labarea", "SoC", "Debug")]),
            ("Run it", [("run", "bash tests/run_soc_all.sh ../riscv-tests", "the whole SoC regression")]),
            ("Interview", [("iv", "SoC and protocols")])]),
 dict(id="proto", name="Protocols and interfaces", col="#e5484d", who="Anyone integrating or verifying interfaces",
      out="Know the on-chip buses, the everyday serial peripherals and the high-speed links, and build and check the simple ones yourself.",
      mods=[("AMBA in depth (Volume 18)", [("ch", "vol18.html#prapb"), ("ch", "vol18.html#prahb"), ("ch", "vol18.html#praxi"), ("ch", "vol18.html#praxis"), ("ch", "vol18.html#prcoh")]),
            ("Serial and system protocols (Volume 18)", [("ch", "vol18.html#pruart"), ("ch", "vol18.html#prspi"), ("ch", "vol18.html#pri2c"), ("ch", "vol18.html#prcan"), ("ch", "vol18.html#prjtag"), ("ch", "vol18.html#prusb"), ("ch", "vol18.html#preth"), ("ch", "vol18.html#prpcie"), ("ch", "vol18.html#prddr"), ("ch", "vol18.html#prmipi")]),
            ("On-chip", [("ch", "vol6.html#buses"), ("ch", "vol6.html#noc"), ("labarea", "Protocols", "Handshakes"), ("labarea", "Protocols", "AMBA")]),
            ("Peripherals", [("ch", "vol6.html#periph"), ("ch", "vol10.html#periphbus"), ("labarea", "Protocols", "Serial"), ("lab", "sipo8")]),
            ("High speed", [("vol", 10), ("ch", "vol10.html#memnow"), ("ch", "vol10.html#linknow")]),
            ("Interview", [("iv", "SoC and protocols")])]),
 dict(id="pd", name="Physical design and timing", col="#6e56cf", who="PD and STA engineers, and designers who need to talk to them",
      out="Take RTL to GDS: libraries, synthesis, floorplan, CTS, routing, timing closure, sign-off and test.",
      mods=[("Basics", [("ch", "vol0.html#cmosgates"), ("ch", "vol0.html#timing"), ("ch", "vol0.html#chipflow")]),
            ("Implementation", [("vol", 12)]),
            ("Static timing analysis (Volume 19)", [("vol", 19)]),
            ("Physical implementation in depth (Volume 21)", [("vol", 21)]),
            ("PDKs and libraries (Volume 27)", [("ch", "vol27.html#pdk"), ("ch", "vol27.html#stdcell"), ("ch", "vol27.html#libchar"), ("ch", "vol27.html#sram")]),
            ("Power, package and integrity (Volume 29)", [("vol", 29)]),
            ("Inside the tools", [("ch", "vol13.html#statiming"), ("ch", "vol13.html#placeroute")]),
            ("Interview", [("iv", "Timing and physical")])]),
 dict(id="dft", name="Design for test", col="#d9607a", who="DFT engineers, and designers who want their blocks to scan cleanly",
      out="Scan, ATPG, at-speed test, compression, memory and logic BIST, JTAG and IJTAG, diagnosis and in-system test, and RTL that is testable from the start.",
      mods=[("Basics", [("ch", "vol12.html#scanatpg"), ("ch", "vol20.html#dfteco"), ("ch", "vol20.html#dftfault")]),
            ("Scan and ATPG", [("ch", "vol20.html#scandesign"), ("ch", "vol20.html#scaninsert"), ("ch", "vol20.html#atpgalg"), ("ch", "vol20.html#atspeed"), ("ch", "vol20.html#dftcomp"), ("labarea", "DFT", "Scan"), ("labarea", "DFT", "Compression"), ("labarea", "DFT", "At-speed")]),
            ("Built-in self-test", [("ch", "vol20.html#mbistrep"), ("ch", "vol20.html#lbist"), ("labarea", "DFT", "Memory BIST"), ("labarea", "DFT", "BIST"), ("labarea", "DFT", "Memory repair")]),
            ("Access and diagnosis", [("ch", "vol20.html#jtagijtag"), ("ch", "vol20.html#diagnosis"), ("labarea", "DFT", "JTAG"), ("labarea", "DFT", "IJTAG")]),
            ("Production and the field", [("ch", "vol20.html#dftsafety"), ("ch", "vol20.html#atepat"), ("ch", "vol20.html#dfthier"), ("ch", "vol20.html#dftsec")]),
            ("Interview", [("iv", "DFT")])]),
 dict(id="lpsec", name="Low power, security and safety", col="#0091ff", who="Architects and designers of battery, connected and automotive products",
      out="Design for energy, power intent (UPF), a root of trust and functional safety.",
      mods=[("All of Volume 11", [("vol", 11)]),
            ("Cryptography and secure boot (Volume 24)", [("vol", 24)]),
            ("Functional safety (Volume 30)", [("vol", 30), ("labarea", "Low power and security", "Safety")]),
            ("Power sign-off (Volume 29)", [("ch", "vol29.html#poweranalysis"), ("ch", "vol29.html#emir"), ("ch", "vol29.html#budgets")]),
            ("Build the blocks", [("labarea", "Security", "Hashes"), ("labarea", "Security", "AES"), ("labarea", "Security", "Keys and boot"), ("labarea", "Security", "Post-quantum")]),
            ("Interview", [("iv", "Low power and security")])]),
 dict(id="ams", name="Analog and mixed-signal", col="#d6409f", who="Digital engineers who must work next to analog, and analog beginners",
      out="Devices, amplifiers, references, converters, PLLs and the analog-digital boundary.",
      mods=[("Devices", [("ch", "vol0.html#mosfet"), ("ch", "vol0.html#cmosinv")]), ("Analog", [("vol", 9)]),
            ("Analog and mixed-signal design (Volume 22)", [("vol", 22)]),
            ("Mixed-signal digital", [("labarea", "Mixed-signal", "Converters"), ("labarea", "Mixed-signal", "Clocks"), ("labarea", "Mixed-signal", "Sensors")]),
            ("Interview", [("iv", "Analog and mixed signal")])]),
 dict(id="sw", name="Embedded software and Linux", col="#12a594", who="Firmware engineers and hardware engineers who bring up silicon",
      out="From assembly and the ABI to bare-metal drivers, an RTOS, OpenSBI and the road to Linux on this SoC.",
      mods=[("The machine", [("ch", "vol1.html#assembly"), ("ch", "vol1.html#functions"), ("ch", "vol1.html#toolchain")]),
            ("Kernel basics", [("ch", "vol3.html#boot"), ("ch", "vol3.html#minikernel")]),
            ("On the SoC", [("vol", 14), ("ch", "vol6.html#opensbi")]),
            ("Linux on the SoC (Volume 31)", [("vol", 31), ("run", "python3 tools/opensbi/gen_dts.py 2 > build/soc2.dts && dtc -I dts -O dtb -o build/soc2.dtb build/soc2.dts", "the SoC's device tree, compiled")]),
            ("Interview", [("iv", "Embedded and firmware")])]),
 dict(id="acc", name="Accelerators and DSP", col="#ffb224", who="Engineers building AI, signal-processing and communication hardware",
      out="Fixed-point DSP, filters, FFT, communications blocks, and GPU/NPU/TPU-style accelerators with their memory systems.",
      mods=[("DSP and comms", [("vol", 7)]), ("Accelerators", [("vol", 8)]),
            ("AI hardware now", [("ch", "vol8.html#llminfer"), ("ch", "vol8.html#lowprec"), ("ch", "vol8.html#attnhw"), ("ch", "vol8.html#aifabric"), ("labarea", "Accelerators", "Number formats"), ("run", "python3 examples/ai/llm_bound.py", "tokens per second from bandwidth")]),
            ("Before silicon", [("ch", "vol26.html#emul"), ("ch", "vol26.html#fpgaproto")]),
            ("Interview", [("iv", "FPGA and accelerators")])]),
 dict(id="eda", name="EDA internals", col="#8e4ec6", who="Tool developers and engineers who want to know why tools behave as they do",
      out="The algorithms inside synthesis, formal, timing and place-and-route, with runnable versions.",
      mods=[("All of Volume 13", [("vol", 13)]), ("AI in EDA", [("ch", "vol13.html#mleda"), ("ch", "vol13.html#llmrtl")])]),
 dict(id="lead", name="Engineering leadership", col="#978365", who="Leads, managers and founders",
      out="Specifications, schedules, staffing, IP selection, chip economics and case studies.",
      mods=[("Practice", [("ch", "vol16.html#practice"), ("ch", "vol16.html#specs"), ("ch", "vol16.html#schedule"), ("ch", "vol16.html#economics"), ("ch", "vol16.html#casestudies")]),
            ("Bring-up", [("ch", "vol16.html#bringup"), ("ch", "vol16.html#errata"), ("ch", "vol12.html#postsi")]),
            ("From first silicon to production (Volume 26)", [("ch", "vol26.html#silbringup"), ("ch", "vol26.html#charact"), ("ch", "vol26.html#qual"), ("ch", "vol26.html#yieldramp")]),
            ("Buying IP and architecture decisions", [("ch", "vol27.html#ipselect"), ("ch", "vol28.html#archflow"), ("ch", "vol28.html#archspec")]),
            ("Shipping: reviews, CI, tape-out (Volume 32)", [("ch", "vol32.html#reviews"), ("ch", "vol32.html#hwci"), ("ch", "vol32.html#tochecklist"), ("ch", "vol32.html#ecoflow")]),
            ("Running the business", [("ch", "vol16.html#bizmodels"), ("ch", "vol16.html#bizproduct"), ("ch", "vol16.html#bizcost"), ("ch", "vol16.html#bizfund"), ("run", "python3 examples/business/chipcost.py", "unit cost, NRE and price")]),
            ("Interview", [("iv", "Engineering practice")])]),
]

def track_steps(tr, reg, probs):
    out = []
    for name, steps in tr["mods"]:
        items = []
        for s in steps:
            k = s[0]
            if k == "ch": items.append(("read", s[1], reg.title(s[1])))
            elif k == "vol":
                if s[1] not in reg.vol: reg.problems.append(f"platform: track {tr['id']} names missing volume {s[1]}"); continue
                items += [("read", h, t) for h, t in reg.vol[s[1]] if not h.endswith("-sources")]
            elif k == "lab":
                p = probs.get(s[1])
                if not p: reg.problems.append(f"platform: track {tr['id']} names missing lab problem {s[1]}"); continue
                items.append(("lab", f"lab.html#{p['id']}", p["title"]))
            elif k == "labarea":
                ps = [p for p in probs.values() if p["track"] == s[1] and p["area"] == s[2]]
                if not ps: reg.problems.append(f"platform: track {tr['id']}: no lab problems in {s[1]} / {s[2]}")
                items += [("lab", f"lab.html#{p['id']}", p["title"]) for p in ps]
            elif k == "iv":
                n = sum(1 for t in interviews_data.T if t[0] == s[1])
                if not n: reg.problems.append(f"platform: no interview questions for {s[1]}")
                items.append(("iv", f"interviews.html#t={s[1]}", f"{s[1]}: {n} interview questions"))
            elif k == "run": items.append(("run", s[1], s[2]))
        out.append((name, items))
    return out

# ----------------------------------------------------------------------------- pages
def routes_data(ctx, reg, probs):
    """Lessons and problems per route, for certificates (server/routes_data.js) and the owner's chapter view (lessonmap.json)."""
    L = lessons(ctx["vols"])
    by_ch = {}
    for v, cid, ct, lid, lt in L: by_ch.setdefault(f"vol{v}.html#{cid}", []).append(f"vol{v}.html#{lid}")
    routes = {}
    for tr in TRACKS:
        mods = track_steps(tr, reg, probs)
        les, labs = [], []
        for _, items in mods:
            for k, h, t in items:
                if k == "read": les += [x for x in by_ch.get(h, []) if x not in les]
                elif k == "lab":
                    pid = h.split("#")[1]
                    if pid not in labs: labs.append(pid)
        routes[tr["id"]] = {"name": tr["name"], "lessons": les, "labs": labs}
    lmap, order = {}, {}
    for v, cid, ct, lid, lt in L:
        order.setdefault((v, cid), len([1 for (vv, _) in order if vv == v]))
        lmap[f"vol{v}.html#{lid}"] = [v, cid, ct, order[(v, cid)]]
    return routes, lmap

def page_tracks(ctx, reg, probs):
    cards, bodies = [], []
    for tr in TRACKS:
        mods = track_steps(tr, reg, probs)
        nr = sum(1 for _, it in mods for x in it if x[0] == "read"); nl = sum(1 for _, it in mods for x in it if x[0] == "lab")
        ni = sum(1 for _, it in mods for x in it if x[0] == "iv")
        labs = [x[1].split("#")[1] for _, it in mods for x in it if x[0] == "lab"]
        cards.append(f'<a class="tcard" style="--tc:{tr["col"]}" href="#{tr["id"]}"><b>{E(tr["name"])}</b><span>{E(tr["out"])}</span>'
                     f'<small>{nr} chapters &#183; {nl} lab problems{" &#183; interview" if ni else ""}</small><i class="tprog" data-labs="{" ".join(labs)}"></i></a>')
        ms = []
        for i, (name, items) in enumerate(mods, 1):
            li = []
            for k, h, t in items:
                if k == "run": li.append(f'<li class="k-run"><span class="kk">Run</span><code>{E(h)}</code> <i>{E(t)}</i></li>')
                else:
                    lab_id = h.split("#")[1] if k == "lab" else ""
                    li.append(f'<li class="k-{k}"{f" data-lab={lab_id}" if lab_id else ""}><span class="kk">{dict(read="Read", lab="Prove", iv="Interview")[k]}</span>'
                              f'<a href="{h}">{E(t)}</a></li>')
            ms.append(f'<div class="tmod"><div class="tnum">{i}</div><div><h4>{E(name)}</h4><ul>{"".join(li)}</ul></div></div>')
        bodies.append(f'<section class="track" id="{tr["id"]}" style="--tc:{tr["col"]}"><div class="thead"><h2>{E(tr["name"])}</h2>'
                      f'<p><b>For:</b> {E(tr["who"])}</p><p><b>You will be able to:</b> {E(tr["out"])}</p></div>{"".join(ms)}'
                      f'<div class="tcert"><button class="btn-gold tcbtn" data-route="{tr["id"]}">Get the certificate</button>'
                      f'<span class="tcmsg">Read at least 80% of the lessons and prove at least 80% of the problems on this route.</span></div></section>')
    inner = (topbar("tracks.html") + phero("Routes", "Routes through", "the atlas",
             "Each route takes one job through the book, the Proving Ground and the Interview Room. Follow the modules in order; problems you prove are ticked here too.",
             [(len(TRACKS), "routes"), (ctx["stats"]["chapters"], "chapters"), (len(lab.all_exports()), "graded problems"), (len(interviews_data.T), "interview questions")])
             + f'<main class="band"><div class="band-in"><div class="tcards">{"".join(cards)}</div>{"".join(bodies)}</div></main>' + footer())
    return ctx["page"]("Silicon Atlas · Routes", "Role-based routes: RTL design, verification, architecture, SoC, protocols, physical design, low power, analog, embedded, accelerators, EDA, leadership.",
                       inner, ctx["css"], TRACKS_JS, "tracks.html")

TRACKS_JS = r"""
(function(){ document.querySelectorAll('.tcbtn').forEach(b=>b.onclick=async()=>{ const m=b.parentNode.querySelector('.tcmsg'); b.disabled=true; m.textContent='Checking your progress...';
  try{ const A=window.atlasAccount; if(!A||!A.user){ m.innerHTML='Sign in on the site to get certificates.'; return; } await A.sync();
    const r=await fetch('/api/cert',{method:'POST',headers:{'x-atlas':'1','content-type':'application/json'},body:JSON.stringify({route:b.dataset.route})}); const j=await r.json().catch(()=>({}));
    if(j.ok){ m.innerHTML='Done: <a href="'+j.url+'">open your certificate</a> (shareable link).'; }
    else if(j.lessonsTotal!==undefined){ m.textContent='Not yet: '+j.lessons+' of '+j.lessonsTotal+' lessons read (need '+Math.ceil(.8*j.lessonsTotal)+'), '+j.labs+' of '+j.labsTotal+' problems proved (need '+Math.ceil(.8*j.labsTotal)+').'; }
    else m.textContent=j.error||'Could not check.'; } catch(e){ m.textContent='The site\'s server is not reachable.'; } finally { b.disabled=false; } }); })();
(function(){ let done={}; try{ done=JSON.parse(localStorage.getItem('sa-lab')||'{}'); }catch(e){}
document.querySelectorAll('[data-lab]').forEach(li=>{ if(done[li.dataset.lab]) li.classList.add('done'); });
document.querySelectorAll('.tprog').forEach(el=>{ const ids=(el.dataset.labs||'').split(' ').filter(Boolean); if(!ids.length) return;
  const n=ids.filter(i=>done[i]).length; el.style.setProperty('--p', (100*n/ids.length)+'%'); el.title=n+' of '+ids.length+' lab problems solved'; });
})();
"""

def page_lab(ctx, reg, probs_list):
    ALL = lab.all_exports()
    data = json.dumps(ALL, separators=(",", ":")).replace("</", "<\\/")
    for p in lab.PROBLEMS:
        if p.get("ch"): reg.title(p["ch"])
    ev = ctx["ev"].get("lab", {})
    proof = (f'Every problem is checked before release: the reference solution passes, the starter fails, every hidden bug is caught '
             f'({ev.get("solutions_pass", "?")}/{ev.get("problems", "?")} validated, {ev.get("mutants", "?")} hidden bugs).') if ev else ""
    tracks = sorted({p["track"] for p in lab.PROBLEMS})
    inner = (topbar("lab.html") + phero("Proving Ground", "Prove it on", "real RTL",
             "Write, fix, optimise and verify hardware in your browser. Your code is graded by Yosys running locally (WebAssembly): "
             "it is <b>proved</b> equal to the specification, cycle by cycle from reset, not just simulated on a few vectors. Nothing is uploaded.",
             [(len(ALL), "problems"), (len(tracks), "areas"), ("5", "kinds: implement, fix, debug, optimise, verify")])
             + f'''<main class="lab band"><div class="band-in labgrid">
<aside class="lablist"><input id="lq" type="search" placeholder="Filter problems" aria-label="Filter problems">
<div class="lfil" id="lfil"></div><div id="lprog" class="lprog"></div><ol id="lol"></ol></aside>
<section class="labmain" id="lmain"><div class="lempty"><h2>Pick a problem</h2>
<p>Start with <a href="#mux4">4-to-1 multiplexer</a> if you are new, or <a href="#vcnt">Catch the runaway counter</a> to try assertion-based verification.</p>
<h3>How grading works</h3><table><tr><th>Kind</th><th>What you do</th><th>How it is judged</th></tr>
<tr><td>Implement</td><td>Write the module from the spec</td><td>Formal equivalence with a hidden reference: every input (combinational) or every input sequence for N cycles after reset (sequential)</td></tr>
<tr><td>Fix</td><td>Find and repair the bug</td><td>Same proof; a failing check shows the exact cycle where your design and the specification differ</td></tr>
<tr><td>Debug</td><td>One realistic bug (an operator, constant, condition, index) planted in a working design</td><td>Same proof. Every planted bug is proved to change the behaviour before it is published</td></tr>
<tr><td>Optimise</td><td>Make it smaller</td><td>Same proof, then synthesis to generic gates must meet the target count</td></tr>
<tr><td>Verify</td><td>Write assertions</td><td>They must hold on the correct design and fail on every hidden buggy version</td></tr></table>
<p class="note">{E(proof)} The first check downloads the Yosys engine once (tens of MB; your browser caches it).</p></div></section>
</div></main>
<script id="lab-data" type="application/json">{data}</script>''' + footer())
    js = LAB_JS.replace("__WORKER__", json.dumps(WORKER_JS)).replace("__VER__", YOWASP_VER)
    return ctx["page"]("Silicon Atlas · Proving Ground", "Graded RTL and verification problems, proved correct in your browser with Yosys.", inner, ctx["css"], js, "lab.html")

WORKER_JS = r"""
let runYosys = null, src = '';
async function load(bases){ for (const b of bases){ try { const m = await import(b + 'bundle.js'); runYosys = m.runYosys; src = b; return; } catch(e) { postMessage({t:'note', m:'Could not load from ' + b}); } } throw new Error('Could not load Yosys from any source'); }
onmessage = async (e) => {
  const d = e.data;
  try {
    if (!runYosys) { postMessage({t:'phase', m:'Loading Yosys (first time only)'}); await load(d.bases); }
    let log = '';
    const dec = new TextDecoder();
    const io = { stdout:(b)=>{ if(b) log += dec.decode(b); }, stderr:(b)=>{ if(b) log += dec.decode(b); },
      fetchProgress: (p)=>{ if (p && p.totalLength) postMessage({t:'progress', done:p.doneLength, total:p.totalLength}); } };
    try { await runYosys(['-s', 'run.ys'], Object.assign({}, d.files, {'run.ys': d.script}), io); } catch (err) { log += '\n[yosys exited: ' + (err && err.code !== undefined ? err.code : err) + ']'; }
    postMessage({t:'done', id:d.id, log: log.replace(/\x1b\[[0-9;]*m/g, '')});
  } catch (err) { postMessage({t:'fatal', id:d.id, m:String(err && err.message || err)}); }
};
"""

LAB_JS = r"""
(function(){
const P = JSON.parse(document.getElementById('lab-data').textContent);
const byId = Object.fromEntries(P.map(p=>[p.id,p]));
for (const p of P) if (p.base) { const b = byId[p.base]; for (const k of ['spec','jobs','ch','top','userfile','design']) if (p[k]===undefined) p[k] = b[k];
  p.spec = '<p class="dbg">This design meets the specification below except for <b>one</b> planted bug. Find it with the checker, fix it, prove it.</p>' + b.spec; }
const VER='__VER__';
const qs = new URLSearchParams(location.search);
const BASES = qs.get('yosys') ? [new URL(qs.get('yosys'), location.href).href] :
  ['https://cdn.jsdelivr.net/npm/@yowasp/yosys@'+VER+'/gen/', 'https://unpkg.com/@yowasp/yosys@'+VER+'/gen/', new URL('yosys/', location.href).href];
let store = {}; try { store = JSON.parse(localStorage.getItem('sa-lab')||'{}'); } catch(e) {}
let code = {}; try { code = JSON.parse(localStorage.getItem('sa-lab-code')||'{}'); } catch(e) {}
const save = ()=>{ try { localStorage.setItem('sa-lab', JSON.stringify(store)); localStorage.setItem('sa-lab-code', JSON.stringify(code)); } catch(e) {} };
const esc = s => String(s).replace(/[&<>"]/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const b64 = s => decodeURIComponent(escape(atob(s)));
let worker = null, busy = false, jobId = 0, pending = null;
function getWorker(){
  if (worker) return worker;
  const url = URL.createObjectURL(new Blob([__WORKER__], {type:'text/javascript'}));
  worker = new Worker(url, {type:'module'});
  worker.onmessage = (e)=>{ const d=e.data; if (d.t==='progress') status('Downloading Yosys: '+Math.round(100*d.done/d.total)+'%');
    else if (d.t==='phase') status(d.m); else if (d.t==='note') {} else if (pending) { const p=pending; pending=null; p(d); } };
  return worker;
}
function runJob(files, script){ return new Promise(res=>{ pending = res; getWorker().postMessage({id:++jobId, files, script, bases:BASES}); }); }
function verdict(log){ if (/no model found: SUCCESS|no model found/.test(log)) return 'pass'; if (/model found: FAIL|proof did fail/.test(log)) return 'fail'; return 'error'; }
let statusEl = null; function status(m){ if (statusEl) statusEl.textContent = m; }

// ---- list
const tracks = [...new Set(P.map(p=>p.track))], kinds = [...new Set(P.map(p=>p.kindl))];
let fTrack = '', fKind = '';
const lfil = document.getElementById('lfil');
lfil.innerHTML = '<div>' + ['All'].concat(tracks).map(t=>'<button class="chipb" data-t="'+(t==='All'?'':esc(t))+'">'+esc(t)+'</button>').join('') + '</div><div>' +
  ['All kinds'].concat(kinds).map(k=>'<button class="chipb" data-k="'+(k==='All kinds'?'':esc(k))+'">'+esc(k)+'</button>').join('') + '</div>';
lfil.onclick = e=>{ const b=e.target.closest('button'); if(!b) return; if (b.dataset.t!==undefined) fTrack=b.dataset.t; if (b.dataset.k!==undefined) fKind=b.dataset.k; list(); };
document.getElementById('lq').oninput = list;
function list(){
  const q = document.getElementById('lq').value.toLowerCase();
  lfil.querySelectorAll('button').forEach(b=>b.classList.toggle('on', (b.dataset.t!==undefined && b.dataset.t===fTrack) || (b.dataset.k!==undefined && b.dataset.k===fKind)));
  const cur = location.hash.slice(1);
  document.getElementById('lol').innerHTML = P.filter(p=>(!fTrack||p.track===fTrack)&&(!fKind||p.kindl===fKind)&&(!q||(p.title+' '+p.area+' '+p.track).toLowerCase().includes(q)))
    .map(p=>'<li class="'+(store[p.id]?'done ':'')+(p.id===cur?'cur':'')+'"><a href="#'+p.id+'"><b>'+esc(p.title)+'</b><span>'+esc(p.kindl)+' &#183; '+esc(p.levell)+' &#183; '+esc(p.area)+'</span></a></li>').join('');
  const n = P.filter(p=>store[p.id]).length;
  document.getElementById('lprog').innerHTML = '<i style="--p:'+(100*n/P.length)+'%"></i><span>'+n+' / '+P.length+' solved</span>';
}

// ---- trace table from Yosys -show-ports
function trace(log, kind){
  const rows = {}; const times = new Set(); let inTable = false;
  for (const line of log.split('\n')) {
    if (/Time\s+Signal Name/.test(line)) { inTable = true; continue; }
    if (/^\s*Signal Name\s+Dec/.test(line)) { inTable = 'comb'; continue; }
    if (!inTable) continue;
    if (inTable === 'comb') { const c = line.match(/^\s*\\?(\S+)\s+(-?\d+|\S+)\s+(\S+)\s+(\S+)\s*$/); if (c && !/^-+$/.test(c[1])) { (rows[c[1]] = rows[c[1]] || {})[0] = c[3]; times.add(0); continue; } }
    const m = line.match(/^\s*(\d+)\s+\\?(\S+)\s+(-?\d+|-?x+|\S+)\s+(\S+)\s+(\S+)\s*$/);
    if (m) { (rows[m[2]] = rows[m[2]] || {})[+m[1]] = m[4]; times.add(+m[1]); continue; }
    if (/^\s*init\s/.test(line) || /^\s*-+/.test(line)) continue;
    if (line.trim()==='' && times.size) break;
  }
  let T = [...times].sort((a,b)=>a-b); if (!T.length) return '';
  let names = Object.keys(rows).filter(n=>n!=='trigger' && n!=='in_clk' && n!=='clk');
  const g0 = names.filter(n=>n.startsWith('gold_'));
  if (g0.length) { const bad = T.find(t=>g0.some(g=>(rows[g]||{})[t]!==(rows['gate_'+g.slice(5)]||{})[t])); if (bad!==undefined) T = T.filter(t=>t<=bad); }
  const ins = names.filter(n=>n.startsWith('in_')), gold = names.filter(n=>n.startsWith('gold_'));
  const lanes = [];
  if (gold.length) {
    for (const n of ins) lanes.push({label:n.slice(3), n, cls:'tin'});
    for (const g of gold) { const o=g.slice(5); lanes.push({label:'expected '+o, n:g, cls:'texp'}); lanes.push({label:'yours '+o, n:'gate_'+o, cls:'tyou', cmp:g}); }
  } else for (const n of names) lanes.push({label:n, n, cls:''});
  let tbl = '<table><tr><th>cycle</th>'+T.map(t=>'<th>'+t+'</th>').join('')+'</tr>';
  for (const L of lanes) tbl += '<tr class="'+L.cls+'"><td>'+esc(L.label)+'</td>'+T.map(t=>{ const v=(rows[L.n]||{})[t]; const bad = L.cmp && (rows[L.cmp]||{})[t]!==v; return '<td'+(bad?' class="bad"':'')+'>'+esc(v===undefined?'':v)+'</td>'; }).join('')+'</tr>';
  tbl += '</table>';
  if (T.length === 1) return '<div class="trace"><div class="tview">'+tbl.replace('<th>cycle</th><th>0</th>','<th>signal</th><th>value</th>')+'</div><p class="tnote">Values in hex. One input combination where your output differs from the specification (red).</p></div>';
  const id = 'wv'+(++trace.n);
  setTimeout(()=>waveInit(id, rows, T, lanes), 0);
  return '<div class="trace"><div class="wtabs"><button class="on" data-v="w">Waveform</button><button data-v="t">Table</button><span class="wz"><button data-z="-">&#8722;</button><button data-z="+">+</button></span></div>'+
    '<div class="wview" id="'+id+'"></div><div class="tview" hidden>'+tbl+'</div>'+
    '<p class="tnote">Values in hex. '+(gold.length?'Cycle 1 applies reset; the trace ends at the first cycle where your design differs (red). Move over the waveform to read values at a cycle.':'The checker failed at the last cycle shown.')+'</p></div>';
}
trace.n = 0;
// ---- waveform viewer: clock, single bits as levels, buses as hexagons; red where yours differs from expected
function waveInit(id, rows, T, lanes){
  const host = document.getElementById(id); if (!host) return;
  const box = host.closest('.trace'); let cw = Math.max(34, Math.min(70, 640 / T.length));
  const bitOnly = n => T.every(t=>{ const v=(rows[n]||{})[t]; return v===undefined || v==='0' || v==='1'; });
  const partner = n => n.startsWith('gold_') ? 'gate_'+n.slice(5) : n.startsWith('gate_') ? 'gold_'+n.slice(5) : n;
  const isBit = n => bitOnly(n) && bitOnly(partner(n));
  const LW = 120, LH = 30, top = 22;
  function draw(){
    const W = LW + T.length*cw + 10, H = top + (lanes.length+1)*LH + 8;
    let g = '';
    // grid and cycle numbers
    T.forEach((t,i)=>{ const x = LW + i*cw; g += '<line x1="'+x+'" y1="'+(top-6)+'" x2="'+x+'" y2="'+(H-6)+'" class="wg"/><text x="'+(x+cw/2)+'" y="14" class="wc">'+t+'</text>'; });
    // clock lane
    let y = top + 6, d = 'M'+LW+' '+(y+16);
    T.forEach((t,i)=>{ const x = LW+i*cw; d += ' V'+(y+2)+' H'+(x+cw/2)+' V'+(y+16)+' H'+(x+cw); });
    g += '<text x="8" y="'+(y+14)+'" class="wl">clk</text><path d="'+d+'" class="wclk"/>';
    lanes.forEach((L,k)=>{
      const y0 = top + (k+1)*LH + 6, r = rows[L.n]||{}, c = L.cmp ? (rows[L.cmp]||{}) : null;
      g += '<text x="8" y="'+(y0+14)+'" class="wl '+L.cls+'">'+esc(L.label.length>15?L.label.slice(0,14)+'…':L.label)+'</text>';
      T.forEach((t,i)=>{ if (c && c[t]!==r[t]) g += '<rect x="'+(LW+i*cw)+'" y="'+(y0-2)+'" width="'+cw+'" height="'+(LH-6)+'" class="wbad"/>'; });
      if (isBit(L.n)) {
        let p = ''; T.forEach((t,i)=>{ const v = r[t]==='1' ? y0+2 : y0+18, x = LW+i*cw; p += (i?' V'+v:'M'+x+' '+v)+' H'+(x+cw); });
        g += '<path d="'+p+'" class="wbit '+L.cls+'"/>';
      } else {
        let i = 0;
        while (i < T.length) { let j = i; while (j+1 < T.length && r[T[j+1]]===r[T[i]]) j++;
          const x1 = LW+i*cw, x2 = LW+(j+1)*cw, m = 4;
          g += '<path d="M'+x1+' '+(y0+10)+' L'+(x1+m)+' '+(y0+2)+' H'+(x2-m)+' L'+x2+' '+(y0+10)+' L'+(x2-m)+' '+(y0+18)+' H'+(x1+m)+' Z" class="wbus '+L.cls+'"/>';
          const v = r[T[i]]; if (v!==undefined && x2-x1 > 18) g += '<text x="'+((x1+x2)/2)+'" y="'+(y0+14)+'" class="wv">'+esc(String(v).length*7 > x2-x1-8 ? String(v).slice(0, Math.max(1,(x2-x1-8)/7|0))+'…' : v)+'</text>';
          i = j+1; }
      }
    });
    g += '<line class="wcur" x1="-10" x2="-10" y1="'+(top-6)+'" y2="'+(H-6)+'"/>';
    host.innerHTML = '<div class="wscroll"><svg width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'">'+g+'</svg></div><div class="wread"></div>';
    const svg = host.querySelector('svg'), cur = svg.querySelector('.wcur'), rd = host.querySelector('.wread');
    svg.addEventListener('pointermove', e=>{ const b = svg.getBoundingClientRect(), x = e.clientX - b.left, i = Math.floor((x-LW)/cw);
      if (i<0 || i>=T.length) { rd.innerHTML=''; cur.setAttribute('x1',-10); cur.setAttribute('x2',-10); return; }
      const cx = LW + i*cw + cw/2; cur.setAttribute('x1',cx); cur.setAttribute('x2',cx);
      rd.innerHTML = '<b>cycle '+T[i]+'</b>' + lanes.map(L=>{ const v=(rows[L.n]||{})[T[i]], bad = L.cmp && (rows[L.cmp]||{})[T[i]]!==v; return '<span class="'+(bad?'bad':'')+'">'+esc(L.label)+' = <code>'+esc(v===undefined?'-':v)+'</code></span>'; }).join(''); });
  }
  draw();
  box.querySelector('.wtabs').onclick = e => { const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.v) { box.querySelectorAll('.wtabs [data-v]').forEach(x=>x.classList.toggle('on', x===b)); box.querySelector('.wview').hidden = b.dataset.v!=='w'; box.querySelector('.tview').hidden = b.dataset.v!=='t'; box.querySelector('.wz').hidden = b.dataset.v!=='w'; }
    if (b.dataset.z) { cw = Math.max(18, Math.min(140, cw * (b.dataset.z==='+' ? 1.35 : 1/1.35))); draw(); } };
}
function errors(log){ const l = log.split('\n').filter(x=>/ERROR|error:|syntax error|Warning: (Identifier|wire)/.test(x)).slice(0,6); return l.length ? '<pre class="lerr">'+esc(l.join('\n'))+'</pre>' : '<pre class="lerr">'+esc(log.split('\n').slice(-12).join('\n'))+'</pre>'; }

// ---- problem view
function show(id){
  const p = byId[id]; const m = document.getElementById('lmain'); if (!p) return;
  const src = code[id] || p.starter;
  m.innerHTML = '<div class="lhead"><span class="lk k-'+p.kind+'">'+esc(p.kindl)+'</span><span class="lv">'+esc(p.levell)+'</span><span class="la">'+esc(p.track)+' &#183; '+esc(p.area)+'</span>'+(store[id]?'<span class="lok">Solved</span>':'')+'</div>'+
    '<h2>'+esc(p.title)+'</h2><div class="lspec">'+p.spec+'</div>'+
    (p.design ? '<h4>The design under test</h4><pre class="code lro">'+esc(p.design)+'</pre>' : '')+
    '<div class="ledit"><div class="lbar"><b>'+esc(p.userfile==='chk.v'?'Your checker':'Your design')+'</b><span>SystemVerilog &#183; module <code>'+esc(p.kind==='verify'?p.top+'_chk':p.top)+'</code></span></div>'+
    '<textarea id="lsrc" spellcheck="false" autocapitalize="off" autocomplete="off">'+esc(src)+'</textarea></div>'+
    '<div class="lbtns"><button class="btn-gold" id="lrun">Run checks</button><button class="btn-ghost2" id="lreset">Reset to starter</button><button class="btn-ghost2" id="lhint">Hint</button>'+
    (p.ch?'<a class="btn-ghost2" href="'+p.ch+'">Read the chapter &#8599;</a>':'')+'<span id="lstat" class="lstat"></span></div>'+
    '<div id="lhintbox" class="lhint" hidden>'+p.hint+(p.hint2?' <details><summary>Still stuck?</summary>'+esc(p.hint2)+'</details>':'')+'</div><div id="lres" class="lres"></div>'+nextLink(id);
  const ta = document.getElementById('lsrc');
  ta.addEventListener('keydown', e=>{ if (e.key==='Tab') { e.preventDefault(); const s=ta.selectionStart; ta.setRangeText('  ', s, ta.selectionEnd, 'end'); } if ((e.ctrlKey||e.metaKey) && e.key==='Enter') run(p); });
  ta.addEventListener('input', ()=>{ code[id]=ta.value; save(); });
  document.getElementById('lrun').onclick = ()=>run(p);
  document.getElementById('lreset').onclick = ()=>{ if (confirm('Replace your code with the starter?')) { delete code[id]; save(); show(id); } };
  document.getElementById('lhint').onclick = ()=>{ const h=document.getElementById('lhintbox'); h.hidden=!h.hidden; };
  statusEl = document.getElementById('lstat');
  list(); m.scrollIntoView({block:'start'});
}
function nextLink(id){ const i=P.findIndex(p=>p.id===id); const n=P[i+1]; return n ? '<p class="lnext">Next: <a href="#'+n.id+'">'+esc(n.title)+' &#8594;</a></p>' : ''; }
async function run(p){
  if (busy) return; busy = true;
  const res = document.getElementById('lres'), btn = document.getElementById('lrun'); btn.disabled = true;
  const user = { [p.userfile]: document.getElementById('lsrc').value };
  let html = '', allOk = true, t0 = performance.now();
  const tick = setInterval(()=>{ if (statusEl && !/Downloading|Loading/.test(statusEl.textContent)) status('Proving... '+((performance.now()-t0)/1000).toFixed(0)+' s'); }, 500);
  try {
    for (const j of p.jobs) {
      status('Proving: '+j.label);
      const files = Object.assign({}, user); for (const [k,v] of Object.entries(j.files)) files[k] = b64(v);
      const d = await runJob(files, j.script);
      if (d.t==='fatal') { html += '<div class="lr err"><b>Could not start Yosys.</b> '+esc(d.m)+'. Check your connection (the engine loads from a public CDN) and try again.</div>'; allOk=false; break; }
      const v = verdict(d.log);
      const ok = v === j.expect;
      if (!ok) allOk = false;
      let detail = '';
      if (v==='error') detail = '<p>Your code did not elaborate. Yosys says:</p>'+errors(d.log);
      else if (!ok && j.expect==='pass') detail = (p.kind==='verify' ? '<p>An assertion failed on the <b>correct</b> design: your checker is too strict, or fires during or right after reset. Trace:</p>' : '<p>Your design differs from the specification. This input sequence shows it:</p>') + trace(d.log);
      else if (!ok && j.expect==='fail') detail = '<p>Every assertion held on this buggy version: your checker does not notice this bug yet.</p>';
      html += '<div class="lr '+(ok?'ok':'bad')+'"><b>'+(ok?'&#10003; ':'&#10007; ')+esc(j.label)+'</b>'+detail+'</div>';
      res.innerHTML = html;
      if (v==='error') break;
    }
    if (allOk && p.stat) {
      status('Synthesising...');
      const d = await runJob(user, p.stat.script);
      const blk = d.log.slice(d.log.lastIndexOf('==='));
      const m = blk.match(/(\d+)\s+cells/) || blk.match(/Number of cells:\s+(\d+)/); const n = m ? +m[1] : null;
      const ok = n !== null && n <= p.stat.target; if (!ok) allOk = false;
      const cellRows = (blk.match(/^\s+\d+\s+\$_\w+_\s*$/mg)||[]).map(s=>s.trim()).join(', ');
      html += '<div class="lr '+(ok?'ok':'bad')+'"><b>'+(ok?'&#10003; ':'&#10007; ')+'Size: '+(n===null?'?':n)+' gates, target '+p.stat.target+'</b><p class="tnote">'+esc(cellRows)+'</p></div>';
    }
  } finally { clearInterval(tick); busy = false; btn.disabled = false; }
  const secs = ((performance.now()-t0)/1000).toFixed(1);
  if (allOk) { store[p.id] = Date.now(); save(); html = '<div class="lwin">Solved. Every check passed in '+secs+' s.</div>' + html; }
  status(''); res.innerHTML = html; list();
}
window.addEventListener('hashchange', ()=>show(location.hash.slice(1)));
list(); if (location.hash.length > 1) show(location.hash.slice(1));
})();
"""

def page_interviews(ctx, reg, probs):
    tracks = []
    for t in interviews_data.T:
        if t[0] not in tracks: tracks.append(t[0])
    items = []
    for i, (tr, lv, q, a, fus, ch, lab_id) in enumerate(interviews_data.T):
        reg.title(ch)
        if lab_id and lab_id not in probs: reg.problems.append(f"platform: interview links missing lab problem {lab_id}")
        fu = "".join(f'<li><p class="fq">{fq}</p><div class="fa">{fa}</div></li>' for fq, fa in fus)
        links = f'<a href="{ch}">Chapter: {E(reg.title(ch))}</a>' + (f' &#183; <a href="lab.html#{lab_id}">Prove it: {E(probs[lab_id]["title"])}</a>' if lab_id in probs else "")
        items.append(f'<article class="iv" data-t="{E(tr)}" data-l="{lv}" id="q{i+1}"><header><span class="ivn">Q{i+1}</span><span class="ivt">{E(tr)}</span>'
                     f'<span class="ivl">{"Easy Medium Hard".split()[lv-1]}</span></header><h3>{q}</h3>'
                     f'<button class="reveal">Show the model answer</button><div class="ans" hidden><div class="ma">{a}</div>'
                     f'<h4>Follow-ups the interviewer asks next</h4><ol class="fus">{fu}</ol><p class="ivlinks">{links}</p></div></article>')
    nfu = sum(len(t[4]) for t in interviews_data.T)
    inner = (topbar("interviews.html") + phero("Interview Room", "Questions that", "go deeper",
             "Each question comes with a model answer and the follow-ups a good interviewer asks next, the way a real loop drills down. Answer aloud first, then reveal. Every tree links to the chapter that teaches it.",
             [(len(interviews_data.T), "interview questions"), (nfu, "follow-ups"), (len(tracks), "areas")])
             + f'''<main class="band"><div class="band-in ivwrap">
<section class="mock" id="mock"><div class="mockh"><div><span class="pillk">Mock interview</span><h2>Practise like the real loop</h2>
<p>Random questions, a timer per question, answer aloud, then reveal and score yourself honestly. The interviewer drills into one follow-up. At the end you get a report of weak topics with the chapters to read.</p></div>
<div class="mockc"><label>Area<select id="mtr"><option value="">Any area</option>{"".join(f'<option>{E(t)}</option>' for t in tracks)}</select></label>
<label>Level<select id="mlv"><option value="">Mixed</option><option value="1">Easy</option><option value="2">Medium</option><option value="3">Hard</option></select></label>
<label>Questions<select id="mn"><option>5</option><option selected>8</option><option>12</option></select></label>
<label>Minutes each<select id="mmin"><option>2</option><option selected>3</option><option>5</option></select></label>
<button class="btn-gold" id="mgo">Start interview &#8594;</button></div></div><div id="mstage" hidden></div><div id="mhist"></div></section>
<div class="ivbar"><input id="iq" type="search" placeholder="Search questions" aria-label="Search questions">
<div id="ivf">{"".join(f'<button class="chipb" data-t="{E(t)}">{E(t)}</button>' for t in [""] + tracks).replace('data-t="">', 'data-t="">All')}</div>
<label class="ivmode"><input type="checkbox" id="ivopen"> Show all answers</label></div>
<div id="ivlist">{"".join(items)}</div>
<p class="note">For a full interview loop by role (RTL, DV, architecture, PD, firmware), see also <a href="vol16.html#interview">Volume 16: Interview questions by role</a>.</p>
</div></main>''' + footer())
    return ctx["page"]("Silicon Atlas · Interview Room", "Chip-design interview questions with model answers and follow-ups: RTL, verification, architecture, SoC, timing, CDC, low power, firmware.",
                       inner, ctx["css"], IV_JS, "interviews.html")

IV_JS = r"""
(function(){
let ft = ''; const L = [...document.querySelectorAll('.iv')];
const m = location.hash.match(/t=([^&]+)/); if (m) ft = decodeURIComponent(m[1]);
function apply(){ const q = document.getElementById('iq').value.toLowerCase();
  document.querySelectorAll('#ivf button').forEach(b=>b.classList.toggle('on', b.dataset.t===ft));
  L.forEach(a=>{ a.hidden = (ft && a.dataset.t!==ft) || (q && !a.textContent.toLowerCase().includes(q)); }); }
document.getElementById('ivf').onclick = e=>{ const b=e.target.closest('button'); if(!b) return; ft=b.dataset.t; history.replaceState(null,'',ft?'#t='+encodeURIComponent(ft):'#'); apply(); };
document.getElementById('iq').oninput = apply;
document.getElementById('ivlist').onclick = e=>{ const b=e.target.closest('.reveal'); if(!b) return; const a=b.nextElementSibling; a.hidden=!a.hidden; b.textContent = a.hidden?'Show the model answer':'Hide the answer'; };
document.getElementById('ivopen').onchange = e=>{ L.forEach(a=>{ a.querySelector('.ans').hidden=!e.target.checked; a.querySelector('.reveal').textContent = e.target.checked?'Hide the answer':'Show the model answer'; }); };
apply();
// ---- mock interview
const st = document.getElementById('mstage'), KEY='atlas.mock', IVK='atlas.iv';
const load=k=>{ try { return JSON.parse(localStorage.getItem(k)||'null'); } catch(e){ return null; } }, save=(k,v)=>{ try { localStorage.setItem(k, JSON.stringify(v)); } catch(e){} };
let S = null, tick = null;
function shuffle(a){ for (let i=a.length-1;i>0;i--){ const j=Math.random()*(i+1)|0; [a[i],a[j]]=[a[j],a[i]]; } return a; }
document.getElementById('mgo').onclick = ()=>{
  const tr=document.getElementById('mtr').value, lv=document.getElementById('mlv').value, n=+document.getElementById('mn').value;
  let pool = L.filter(a=>(!tr||a.dataset.t===tr)&&(!lv||a.dataset.l===lv));
  const prev = load(IVK)||{}; pool = shuffle(pool).sort((a,b)=>((prev[a.id]||0)===2)-((prev[b.id]||0)===2));   // unseen and weak first
  S = {q: pool.slice(0,n), i:0, res:[], sec:60*+document.getElementById('mmin').value, tr: tr||'Any track'};
  if (!S.q.length) return; st.hidden=false; show(); st.scrollIntoView({behavior:'smooth', block:'start'}); };
function clock(left){ const el=st.querySelector('.mclock'); if(!el) return; const m=Math.max(0,left); el.textContent=(m/60|0)+':'+String(m%60).padStart(2,'0'); el.classList.toggle('late', left<=15); el.style.setProperty('--p', (100*Math.max(0,left)/S.sec)+'%'); }
function show(){ clearInterval(tick); const a=S.q[S.i]; const fus=[...a.querySelectorAll('.fus li')]; const fu=fus.length?fus[Math.random()*fus.length|0]:null;
  st.innerHTML='<div class="mtop"><span>Question '+(S.i+1)+' of '+S.q.length+' &#183; '+a.dataset.t+'</span><span class="mclock" style="--p:100%"></span><button class="btn-ghost2 mstop">End</button></div>'+
   '<div class="mbar"><i style="width:'+(100*S.i/S.q.length)+'%"></i></div><h3 class="mq">'+a.querySelector('h3').innerHTML+'</h3>'+
   '<p class="mhint">Answer aloud, as if to the interviewer. Then reveal.</p><button class="btn-gold mrev">Reveal model answer</button>'+
   '<div class="mans" hidden><div class="ma">'+a.querySelector('.ma').innerHTML+'</div>'+
   (fu?'<div class="mfu"><b>The interviewer follows up:</b><p>'+fu.querySelector('.fq').innerHTML+'</p><button class="btn-ghost2 mfr">Reveal</button><div class="fa" hidden>'+fu.querySelector('.fa').innerHTML+'</div></div>':'')+
   '<p class="mrate">How did you do?</p><div class="mscore"><button data-s="2">&#10003; Nailed it</button><button data-s="1">~ Partly</button><button data-s="0">&#10007; Missed</button></div></div>';
  let left=S.sec; clock(left); tick=setInterval(()=>{ left--; clock(left); if(left===0) reveal(); },1000);
  function reveal(){ clearInterval(tick); st.querySelector('.mans').hidden=false; st.querySelector('.mrev').hidden=true; }
  st.querySelector('.mrev').onclick=reveal;
  const fr=st.querySelector('.mfr'); if(fr) fr.onclick=()=>{ fr.nextElementSibling.hidden=false; fr.hidden=true; };
  st.querySelector('.mstop').onclick=()=>{ clearInterval(tick); report(); };
  st.querySelector('.mscore').onclick=e=>{ const b=e.target.closest('button'); if(!b) return; S.res.push({a, s:+b.dataset.s, t:S.sec-left}); S.i++; S.i<S.q.length?show():report(); };
}
function report(){ clearInterval(tick); if(!S.res.length){ st.hidden=true; return; }
  const iv=load(IVK)||{}; S.res.forEach(r=>iv[r.a.id]=r.s); save(IVK,iv);
  const pts=S.res.reduce((x,r)=>x+r.s,0), pct=Math.round(50*pts/S.res.length);
  const h=load(KEY)||[]; h.push({d:new Date().toISOString().slice(0,10), tr:S.tr, n:S.res.length, pct}); save(KEY,h.slice(-50));
  const weak=S.res.filter(r=>r.s<2);
  const by={}; S.res.forEach(r=>{ const t=r.a.dataset.t; by[t]=by[t]||[0,0]; by[t][0]+=r.s; by[t][1]+=2; });
  st.innerHTML='<div class="mrep"><div class="mring" style="--p:'+pct+'%"><b>'+pct+'%</b><span>score</span></div><div><h3>'+(pct>=80?'Strong round.':pct>=50?'Solid, with gaps to close.':'Good practice: now read and retry.')+'</h3>'+
   '<p>'+S.res.length+' questions &#183; '+S.res.filter(r=>r.s===2).length+' nailed &#183; '+S.res.filter(r=>r.s===1).length+' partly &#183; '+S.res.filter(r=>r.s===0).length+' missed &#183; average '+Math.round(S.res.reduce((x,r)=>x+r.t,0)/S.res.length)+' s per answer</p>'+
   '<div class="mtr">'+Object.entries(by).map(([t,v])=>'<span><i style="--p:'+(100*v[0]/v[1])+'%"></i>'+t+'</span>').join('')+'</div></div></div>'+
   (weak.length?'<h4>Read before the next round</h4><ul class="mweak">'+weak.map(r=>'<li><a href="#'+r.a.id+'">'+r.a.querySelector('h3').textContent+'</a> '+r.a.querySelector('.ivlinks').innerHTML+'</li>').join('')+'</ul>':'')+
   '<div class="lbtns">'+(weak.length?'<button class="btn-gold mretry">Retry the '+weak.length+' I missed</button>':'')+'<button class="btn-ghost2 mclose">Close</button></div>';
  const rt=st.querySelector('.mretry'); if(rt) rt.onclick=()=>{ S={q:weak.map(r=>r.a), i:0, res:[], sec:S.sec, tr:S.tr}; show(); };
  st.querySelector('.mclose').onclick=()=>{ st.hidden=true; hist(); }; hist(); }
function hist(){ const h=load(KEY)||[]; document.getElementById('mhist').innerHTML = h.length ? '<p class="mh">Your last rounds: '+h.slice(-6).reverse().map(x=>'<span>'+x.d+' &#183; '+x.tr+' &#183; <b>'+x.pct+'%</b></span>').join('')+'</p>' : ''; }
hist();
})();
"""

PRESETS = {
 "Counter with an assertion (prove)": ("prove", """// A mod-10 counter and a property: it never leaves 0..9.
// "Prove" checks every input sequence for N cycles after reset.
module top(input clk, rst, en, output reg [3:0] q);
  always @(posedge clk)
    if (rst) q <= 0;
    else if (en) q <= (q == 9) ? 4'd0 : q + 1'b1;
`ifdef FORMAL
  always @(posedge clk) if (!rst) assert (q <= 9);
`endif
endmodule
""", ""),
 "Full adder (synthesise)": ("synth", """module top(input a, b, cin, output s, cout);
  assign s = a ^ b ^ cin;
  assign cout = (a & b) | (cin & (a ^ b));
endmodule
""", ""),
 "Two adders or one? (equivalence)": ("equiv", """module top(input [7:0] a, b, c, input sel, output [7:0] y);
  assign y = sel ? a + c : a + b;
endmodule
""", """module top(input [7:0] a, b, c, input sel, output [7:0] y);
  assign y = a + (sel ? c : b);
endmodule
"""),
 "FSM: sequence detector (synthesise)": ("synth", """module top(input clk, rst, x, output hit);
  typedef enum logic [1:0] {S0, S1, S10, S101} st_t;
  st_t s, n;
  always_comb begin
    n = s;
    case (s)
      S0:   n = x ? S1 : S0;
      S1:   n = x ? S1 : S10;
      S10:  n = x ? S101 : S0;
      S101: n = x ? S1 : S10;
    endcase
  end
  always_ff @(posedge clk) s <= rst ? S0 : n;
  assign hit = (s == S101) && x;
endmodule
""", ""),
 "Find the bug with a proof (prove)": ("prove", """// The spec: count events, saturating at 6 (the value 7 is reserved).
// The proof finds the input sequence that breaks it. Fix the RTL and prove again.
module top(input clk, rst, inc, output reg [2:0] q);
  always @(posedge clk)
    if (rst) q <= 0;
    else if (inc && q != 3'd7) q <= q + 1'b1;
`ifdef FORMAL
  always @(posedge clk) if (!rst) assert (q <= 6);
`endif
endmodule
""", ""),
}

def page_playground(ctx):
    import workbench
    return workbench.page(ctx, topbar, phero, footer, YOWASP_VER)

PG_JS = r"""
(function(){
const X = JSON.parse(document.getElementById('pg-data').textContent);
const VER='__VER__'; const qs=new URLSearchParams(location.search);
const BASES = qs.get('yosys') ? [new URL(qs.get('yosys'), location.href).href] : ['https://cdn.jsdelivr.net/npm/@yowasp/yosys@'+VER+'/gen/', 'https://unpkg.com/@yowasp/yosys@'+VER+'/gen/', new URL('yosys/', location.href).href];
const esc = s => String(s).replace(/[&<>"]/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const $ = id => document.getElementById(id);
let worker=null, pending=null;
function W(){ if (worker) return worker; worker = new Worker(URL.createObjectURL(new Blob([__WORKER__],{type:'text/javascript'})),{type:'module'});
  worker.onmessage = e=>{ const d=e.data; if (d.t==='progress') $('pgs').textContent='Downloading Yosys: '+Math.round(100*d.done/d.total)+'%'; else if (d.t==='phase') $('pgs').textContent=d.m; else if (d.t!=='note' && pending) { const p=pending; pending=null; p(d); } }; return worker; }
const run1 = (files, script)=>new Promise(r=>{ pending=r; W().postMessage({id:1, files, script, bases:BASES}); });
$('pgx').innerHTML = Object.keys(X).map(k=>'<option>'+esc(k)+'</option>').join('');
function load(){ const [a, A, B] = X[$('pgx').value]; $('pga').value = a; $('pgA').value = A; $('pgB').value = B || A; mode(); }
function mode(){ const a=$('pga').value; $('pgBw').hidden = a!=='equiv'; $('pgSw').hidden = a!=='script'; $('pgnl').hidden = !(a==='prove'||a==='equiv'); }
$('pgx').onchange = load; $('pga').onchange = mode;
const hasClk = s => /\binput\b[^;)]*\bclk\b/.test(s);
$('pgrun').onclick = async ()=>{
  const a=$('pga').value, n=Math.max(1, Math.min(60, +$('pgn').value||20)), A=$('pgA').value, B=$('pgB').value;
  let files={'a.v':A}, s='';
  if (a==='synth') s='read_verilog -sv a.v\nsynth -flatten -noabc -top top\nopt -full\nopt_clean -purge\nstat\n';
  if (a==='netlist') s='read_verilog -sv a.v\nsynth -flatten -noabc -top top\nopt -full\nopt_clean -purge\nstat\nwrite_verilog -noattr\n';
  if (a==='prove') s='read_verilog -sv -formal a.v\nprep -top top -flatten\nasync2sync\nsat -verify -prove-asserts -set-assumes -seq '+n+(/\brst\b/.test(A)?' -set-at 1 rst 1 -prove-skip 1':'')+' -set-init-zero -show-ports top\n';
  if (a==='equiv') { files['b.v']=B; s='read_verilog -sv a.v\nrename top __a\nread_verilog -sv b.v\nrename top __b\nproc\nmemory\nflatten\nopt_clean\nasync2sync\nmiter -equiv -flatten -make_outputs __a __b __m\nhierarchy -top __m\nsat -verify -prove trigger 0 '+(hasClk(A)?'-seq '+n+(/\brst\b/.test(A)?' -set-at 1 in_rst 1 -prove-skip 1':'')+' -set-init-zero ':'')+'-show-ports __m\n'; }
  if (a==='script') { files['b.v']=B; s=$('pgS').value; }
  $('pgrun').disabled=true; const t0=performance.now(); $('pgs').textContent='Running...';
  const d = await run1(files, s);
  $('pgrun').disabled=false; $('pgs').textContent='Done in '+((performance.now()-t0)/1000).toFixed(1)+' s';
  if (d.t==='fatal') { $('pgr').innerHTML='<div class="lr err">Could not start Yosys: '+esc(d.m)+'</div>'; return; }
  const log=d.log; let head='';
  if (a==='prove'||a==='equiv') head = /no model found/.test(log) ? '<div class="lr ok"><b>&#10003; Proved'+(a==='equiv'?': the designs are equivalent':': every assertion holds')+'</b></div>' : /model found/.test(log) ? '<div class="lr bad"><b>&#10007; Counterexample found</b> (see the trace in the log below)</div>' : '<div class="lr err"><b>Error</b>: see the log</div>';
  if (a==='synth'||a==='netlist') { const blk=log.slice(log.lastIndexOf('===')); const m=blk.match(/(\d+)\s+cells/); head = m ? '<div class="lr ok"><b>'+m[1]+' cells</b></div>' : '<div class="lr err"><b>Error</b>: see the log</div>'; }
  let body = log;
  if (a==='synth') body = log.slice(log.lastIndexOf('==='));
  if (a==='netlist') { const i=log.lastIndexOf('module top'); const j=log.indexOf('endmodule', i); const k=log.lastIndexOf('==='); body = i>=0 ? log.slice(i, j+9) + '\n\n' + log.slice(k, log.indexOf('End of script', k)) : log; }
  if (a==='prove'||a==='equiv') { const i=log.indexOf('Time Signal'); const j=log.search(/SAT (temporal induction )?proof finished/);
    if (/no model found/.test(log)) body = log.slice(j, log.indexOf('\n', j));
    else if (i>=0) { const k=log.indexOf('\n\n', i); body = log.slice(i, k>0?k:i+8000).split('\n').filter(x=>!/\$auto\$|\$flatten/.test(x)).join('\n') + '\n\n(values: decimal, hex, binary; cycle 1 holds reset)'; }
    else { const e=log.split('\n').filter(x=>/ERROR/.test(x)); body = e.length ? e.join('\n') : log.slice(-4000); } }
  $('pgr').innerHTML = head + '<pre class="lerr">'+esc(body.slice(0, 20000))+'</pre>';
};
load();
})();
"""

COURSES = [
 ("Digital System Design", "UG, 14 weeks, 3 hours a week + lab", [
   ("1", "Number systems, Boolean algebra, minimisation", "vol0.html#boolean", "mux4, dec3to8"),
   ("2", "Combinational blocks", "vol0.html#combo", "prienc8, rotl8, onehot"),
   ("3", "Arithmetic: adders, multipliers", "vol0.html#arith", "popcount8, satadd8, lzc16"),
   ("4", "Latches, flip-flops, registers", "vol0.html#seq", "dffen, edge, sipo8"),
   ("5", "Static timing", "vol0.html#timing", "Interview: setup and hold"),
   ("6", "Finite state machines", "vol0.html#fsm", "seq1011, fsmfix"),
   ("7", "SystemVerilog for synthesis; mid-term", "vol0.html#hdl", "blockfix, cntfix"),
   ("8", "Memories", "vol0.html#memories", "fifo4"),
   ("9", "FIFOs, arbiters, clock-domain crossing", "vol0.html#fifocdc", "rrarb4, gray4"),
   ("10", "Verification basics", "vol0.html#dvbasics", "vcnt"),
   ("11", "CMOS gates and cells", "vol0.html#cmosgates", ""),
   ("12", "The chip flow", "vol0.html#chipflow", "absdiff, cmpconst"),
   ("13-14", "Project: a computer from the parts", "vol0.html#computer", "Atlas-8 on the simulator")]),
 ("Computer Architecture", "UG/PG, 14 weeks", [
   ("1", "What a processor does; numbers", "vol1.html#processor", "cmpfix"),
   ("2", "The RISC-V ISA and encodings", "vol1.html#formats", "rvimm"),
   ("3", "Assembly, the ABI and the toolchain", "vol1.html#functions", "Run the listings in the chapter"),
   ("4", "A single-cycle core", "vol1.html#single-cycle", "rvalu, rvbr, rvrf"),
   ("5", "Pipelining and hazards", "vol1.html#pipeline", ""),
   ("6", "Traps, interrupts, CSRs", "vol1.html#traps", ""),
   ("7", "Privilege modes and virtual memory; mid-term", "vol3.html#vm", ""),
   ("8", "Branch prediction", "vol4.html#bpred", "updown"),
   ("9", "Caches and TLBs", "vol4.html#caches", ""),
   ("10", "Superscalar and out-of-order", "vol4.html#ooo", ""),
   ("11", "Multi-core: coherence", "vol5.html#coherence", ""),
   ("12", "Memory consistency, locks", "vol5.html#consistency", ""),
   ("13", "Real cores and the frontier", "vol4.html#realcores", ""),
   ("14", "Review", "vol16.html#cheatsheet", "Interview Room: Architecture")]),
 ("SoC Design and Verification", "PG / industry, 12 weeks", [
   ("1", "Anatomy of an SoC; buses", "vol6.html#buses", "slice, apbregs"),
   ("2", "Store buffer, shared L2, DRAM", "vol6.html#l2dir", ""),
   ("3", "Interrupts and peripherals", "vol6.html#plic", "uarttx"),
   ("4", "Boot and debug", "vol6.html#bootflow", ""),
   ("5", "Verification toolbox", "vol4.html#vtools", "vhs"),
   ("6", "UVM-style environments, coverage", "vol4.html#uvmenv", ""),
   ("7", "Formal in practice", "vol4.html#formalfv", "varb, vfifo"),
   ("8", "Verifying the SoC", "vol6.html#socverify", ""),
   ("9", "Clocks, resets, CDC", "vol6.html#clkrst", "rstfix"),
   ("10", "Low power and UPF", "vol11.html#upf", ""),
   ("11", "Sign-off; the SoC generator", "vol6.html#signoff", ""),
   ("12", "Project: a new SoC configuration", "vol6.html#socgen", "configs/socgen/*.yaml")]),
 ("VLSI Physical Design", "PG elective, 10 weeks", [
   ("1", "CMOS, cells, the PDK", "vol12.html#pdkintro", ""),
   ("2", "Synthesis and timing", "vol12.html#synthasic", "absdiff"),
   ("3", "Inside STA", "vol13.html#statiming", ""),
   ("4-5", "Floorplan, placement, CTS, routing", "vol12.html#pnr", ""),
   ("6", "Inside placement and routing", "vol13.html#placeroute", ""),
   ("7", "Physical sign-off", "vol12.html#pdsignoff", ""),
   ("8", "Design for test", "vol12.html#scanatpg", ""),
   ("9", "ECOs, memory BIST", "vol12.html#ecoch", ""),
   ("10", "Project: Tiny Tapeout submission", "vol12.html#tapeout", "tt/")]),
]

ONBOARD = [
 ("RTL designer", ["Week 1-2: Volume 0 (skim what you know), the RTL route's Proving Ground problems", "Week 3-4: Volume 6 Buses, Clocks and resets, Register maps; build a block on the SoC",
                   "Month 2: Volume 4 Area and timing; lint and synthesis flow (tests/run_lint.sh, tools/synth)", "Month 3: own a block change end to end through the SoC regression"]),
 ("DV engineer", ["Week 1-2: Verification route chapters; all Verify problems in the Proving Ground", "Week 3-4: run the SoC regression and the co-simulation; read the verification plan chapter",
                  "Month 2: add a checker or coverage to an existing test runner", "Month 3: write a test plan for a new peripheral and close it"]),
 ("Physical design / STA", ["Week 1-2: Volume 0 Timing and The chip flow; Volume 12 PDK and synthesis", "Week 3-4: Floorplan to routing, physical sign-off; the timing interview tree",
                            "Month 2: Volume 13 Inside STA; reproduce the SKY130 block results", "Month 3: the Tiny Tapeout project end to end"]),
 ("Firmware / bring-up", ["Week 1-2: Volume 1 assembly, ABI, toolchain; Volume 14 bare metal", "Week 3-4: boot flow, PLIC, peripherals; run the SoC programs",
                          "Month 2: OpenSBI on the SoC, the device tree, the RTOS", "Month 3: the bring-up checklist on the FPGA build"]),
]

def page_start(ctx, reg, probs):
    folders = [("rtl/", "Every RTL block: Volume 1 cores, the reference multi-cycle core with FPU and vector unit (rtl/mc, rtl/fpu, rtl/vec), the pipelined core (rtl/p5), the multi-core cluster (rtl/mp), the SoC (rtl/soc), peripherals, DSP, accelerators, CDC, security, SerDes, MBIST, Tiny Tapeout"),
               ("tb/", "Testbenches, including the SoC testbench with eight protocol checkers"),
               ("tests/", "The runners behind every claim in the book: each writes a result file into build/"),
               ("sw/", "Software: C and assembly programs, the boot ROM, the mini kernel, the RTOS, OpenSBI payloads, CoreMark port"),
               ("tools/", "Generators and analysers: SoC generator (tools/socgen), register generator, synthesis, power, CDC, PD, EDA algorithms, the Proving Ground validator"),
               ("formal/", "Formal properties and proofs (decoder equivalence, PLIC arbiter, more)"),
               ("configs/socgen/", "SoC configurations in YAML: one file generates the RTL top, headers, linker script, device tree, IP-XACT, datasheet"),
               ("constraints/", "SDC timing constraints for the SoC"), ("upf/", "Power intent (UPF) for the SoC"),
               ("fpga/", "Board build for the Arty A7"), ("tt/", "Tiny Tapeout project"), ("ip/", "Third-party IP (PULP debug module), under its own licence"),
               ("lint/", "Verilator lint waivers"), ("regs/", "Register descriptions")]
    frows = []
    for f, d in folders:
        p = ctx["repo"] / f
        n = sum(1 for x in p.rglob("*") if x.is_file() and "__pycache__" not in x.parts) if p.exists() else 0
        if not n: reg.problems.append(f"platform: guide lists missing folder {f}")
        frows.append(f'<tr><td><a href="{GH}/tree/main/{f.rstrip("/")}" target="_blank" rel="noopener"><code>{f}</code></a></td><td>{n}</td><td>{E(d)}</td></tr>')
    st = ctx["stats"]
    inv = [("The book", f'{st["vols"]} volumes, {st["chapters"]} chapters, about {st["words"] // 1000}k words', "index.html", "Read online; every listing is the tested source and links to GitHub"),
           ("Routes", f"{len(TRACKS)} role-based routes", "tracks.html", "Pick your job; follow the modules; the Proving Ground ticks your progress"),
           ("Proving Ground", f"{len(lab.all_exports())} graded problems", "lab.html", "Implement, fix, optimise, verify; proved correct in your browser"),
           ("Interview Room", f"{len(interviews_data.T)} questions, {sum(len(t[4]) for t in interviews_data.T)} follow-ups", "interviews.html", "Answer aloud, reveal, drill down"),
           ("Workbench", "17 tools: 16 in the browser, plus real SKY130 layouts", "playground.html", "Simulate, prove, time, test, run SPICE and place-and-route your own designs"),
           ("Quiz bank", "every 'Check yourself' question", "vol16.html#quizbank", "Self-test by volume"),
           ("Cheat sheet and glossary", "one table per volume", "vol16.html#cheatsheet", "Revision before an exam or interview"),
           ("Runnable examples", "assembly runs in the page; C runs on QEMU at build time", "vol1.html#assembly", "Press Run on any listing marked runnable"),
           ("Source and tests", "RTL, testbenches, runners, tools", GH, "Clone and reproduce every number")]
    invh = "".join(f'<tr><td><b>{E(a)}</b></td><td>{E(b)}</td><td><a href="{c}"{" target=_blank rel=noopener" if c.startswith("http") else ""}>{E(c.replace(GH, "GitHub"))}</a></td><td>{E(d)}</td></tr>' for a, b, c, d in inv)
    courses = []
    for name, meta, weeks in COURSES:
        rows = "".join(f'<tr><td>{w}</td><td>{E(t)}</td><td><a href="{h}">{E(reg.title(h))}</a></td><td>{lablinks(x, probs)}</td></tr>' for w, t, h, x in weeks)
        courses.append(f'<details class="course"><summary><b>{E(name)}</b><span>{E(meta)}</span></summary><table><tr><th>Week</th><th>Topic</th><th>Read</th><th>Prove / practise</th></tr>{rows}</table></details>')
    onb = "".join(f'<div class="onb"><h4>{E(r)}</h4><ol>{"".join(f"<li>{E(x)}</li>" for x in s)}</ol></div>' for r, s in ONBOARD)
    roles = [("Student (2nd/3rd year)", "Book: Volume 0 then 1", "tracks.html#rtl"), ("Final-year / fresher job hunting", "RTL or DV route + Interview Room", "tracks.html#dv"),
             ("RTL / DV engineer", "Your route; jump in where the Before-you-read strip says", "tracks.html#rtl"), ("Architect", "Architecture route, then SoC", "tracks.html#arch"),
             ("PD / STA engineer", "Physical design route", "tracks.html#pd"), ("Firmware engineer", "Embedded route", "tracks.html#sw"),
             ("Teacher", "Course packs below", "#teach"), ("Team lead / company", "Onboarding plans below", "#industry")]
    roleh = "".join(f'<a class="role" href="{h}"><b>{E(a)}</b><span>{E(b)}</span></a>' for a, b, h in roles)
    inner = (topbar("start.html") + phero("Legend", "How to read", "the atlas",
             "What is in Silicon Atlas, where each part lives, and how to use it, whether you are learning, teaching, hiring or building a chip.",
             [(st["chapters"], "chapters"), (len(lab.all_exports()), "graded problems"), (len(interviews_data.T), "interview questions"), (len(TRACKS), "routes")])
             + f'''<main class="band"><div class="band-in guide">
<section id="who"><h2>1. Who are you?</h2><div class="roles">{roleh}</div></section>
<section id="what"><h2>2. Everything that is here</h2><table class="inv"><tr><th>Part</th><th>Size</th><th>Where</th><th>Use it to</th></tr>{invh}</table></section>
<section id="how"><h2>3. Three ways to use it</h2><div class="ways">
<div><h4>Read</h4><p>Open the <a href="index.html">book</a>. Each chapter starts with <b>Before you read</b> (what it assumes) and goals, and ends with <b>Check yourself</b> questions and <b>Where this leads</b>. Search from the home page.</p></div>
<div><h4>Practise</h4><p>Solve <a href="lab.html">Proving Ground</a> problems (graded by proof in the browser, progress saved on this device), drill <a href="interviews.html">interview questions</a>, try ideas in the <a href="playground.html">Workbench</a>.</p></div>
<div><h4>Run</h4><p>Clone the repository and reproduce any result on Linux (Ubuntu 24.04 tested):</p>
<pre class="code">git clone {GH}.git
cd silicon-atlas
sudo apt install clang lld llvm iverilog make python3 nodejs qemu-user qemu-system-misc yosys
make hello                         # C program on the Volume 1 cores
bash tests/run_vol0.sh             # every Volume 0 block, linted and tested
bash tests/run_soc.sh sw/soc/dma.c 2 flash +stats   # boot the SoC from flash, run DMA
bash tests/run_lint.sh             # Verilator lint, 0 warnings
python3 tools/socgen/socgen.py configs/socgen/atlas_lite.yaml   # generate a new SoC</pre>
<p>The full list of runners, with what each proves, is in the <a href="{GH}#run-everything" target="_blank" rel="noopener">README</a>.</p></div></div></section>
<section id="repo"><h2>4. Where things live in the repository</h2><table class="inv"><tr><th>Folder</th><th>Files</th><th>Contents</th></tr>{"".join(frows)}</table></section>
<section id="teach"><h2>5. For teachers and universities</h2>
<p>Use any part in a course. Text is CC BY-SA 4.0 (reuse and adapt with credit "Silicon Atlas by Shashank Nadig M", share adaptations alike); code is Apache-2.0. Ready-made course packs, each week mapped to a chapter and Proving Ground problems you can set as graded assignments (students' solutions are checked by the same proofs):</p>
{"".join(courses)}
<p><b>Assessment ideas:</b> Proving Ground problems as weekly assignments (ask for a screenshot of the solved panel or the code); Check-yourself questions as quizzes; the SoC generator as a project (a new configuration, proved and booted); Tiny Tapeout as a capstone.</p>
<p><b>Cite it:</b> the repository has a <a href="{GH}/blob/main/CITATION.cff" target="_blank" rel="noopener">CITATION.cff</a>; GitHub's "Cite this repository" button gives APA and BibTeX.</p></section>
<section id="industry"><h2>6. For companies and teams</h2>
<p>Use the book and the Proving Ground for onboarding, the interview questions for structured interview loops, and the SoC, tests and generator as a reference design. Code is Apache-2.0 (commercial use allowed, keep the notices); text is CC BY-SA 4.0.</p>
<div class="onbs">{onb}</div></section>
<section id="faq"><h2>7. Questions</h2>
<details><summary>Is it free?</summary><p>Yes, all of it: the site, the Proving Ground, the source.</p></details>
<details><summary>Do I need to install anything for the Proving Ground?</summary><p>No. A modern browser downloads the Yosys engine once (tens of MB, cached). Your code never leaves your device.</p></details>
<details><summary>Is the Proving Ground a simulator?</summary><p>It is stronger: a SAT solver proves your design equals the specification for <i>every</i> input (combinational) or every input sequence over the stated number of cycles after reset (sequential). When it fails it shows the shortest counterexample.</p></details>
<details><summary>Where is my progress saved?</summary><p>In your browser (local storage), on this device only. Clearing site data resets it.</p></details>
<details><summary>Can I trust the numbers in the book?</summary><p>Every number comes from a script in <code>tests/</code> or <code>tools/</code> whose output is in the repository; the catalogue shows which suites pass.</p></details>
<details><summary>I found a mistake. Where do I report it?</summary><p>Open an issue on <a href="{GH}/issues" target="_blank" rel="noopener">GitHub</a>.</p></details>
</section></div></main>''' + footer())
    return ctx["page"]("Silicon Atlas · Legend", "The legend of Silicon Atlas: what is included, where it lives, how to use it for learning, teaching and industry.", inner, ctx["css"], "", "start.html")

def lablinks(x, probs):
    out = []
    for w in [s.strip() for s in x.split(",") if s.strip()]:
        out.append(f'<a href="lab.html#{w}">{E(probs[w]["title"])}</a>' if w in probs else E(w))
    return ", ".join(out)

def build(ctx):
    reg = Reg(ctx["vols"])
    probs = {p["id"]: p for p in lab.PROBLEMS}
    learn_html, L = page_learn(ctx, reg)
    pages = {"learn.html": learn_html, "start.html": page_start(ctx, reg, probs), "tracks.html": page_tracks(ctx, reg, probs),
             "lab.html": page_lab(ctx, reg, probs), "interviews.html": page_interviews(ctx, reg, probs),
             "playground.html": page_playground(ctx), "me.html": page_me(ctx, L)}
    import accountpages
    pages.update(accountpages.pages(ctx, topbar, phero, footer))
    for h, (lw) in [(p["ch"], 0) for p in lab.PROBLEMS if p.get("ch")]: reg.title(h)
    ctx["search_json"] = search_index(ctx, L)
    ctx["routes"], ctx["lessonmap"] = routes_data(ctx, reg, probs)
    return pages, reg.problems

def page_me(ctx, L):
    dom_of = {n: i for i, (_, _, vs) in enumerate(DOMAINS) for n in vs}
    data = dict(L=[[f"vol{n}.html#{lid}", dom_of.get(n, 0), lt, ct] for n, cid, ct, lid, lt in L],
                D=[d[0] for d in DOMAINS],
                P=[[p["id"], p["track"], p["title"]] for p in lab.all_exports()],
                I=[[f"q{i + 1}", t[0]] for i, t in enumerate(interviews_data.T)],
                V={v["n"]: v["title"] for v in ctx["vols"] if not v.get("empty")})
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    inner = (topbar("me.html") + phero("My Atlas", "Your", "progress",
             "Everything you read, solved and practised. Signed in, it is kept on every device you use.",
             [("&#8211;", "lessons read"), ("&#8211;", "problems solved"), ("&#8211;", "day streak")]).replace("<b>&amp;#8211;</b>", "<b>&#8211;</b>")
             + f"""<main class="band"><div class="band-in me">
<div class="mecards"><section class="mecard mecont"><h3>Continue where you left off</h3><div id="mcont"></div></section>
<section class="mecard"><h3>Streak</h3><div id="mstreak"></div></section></div>
<section class="mecard"><div class="meh"><h3>Skill map</h3><span>share of lessons read in each domain</span></div><div class="meskill"><div id="mradar"></div><div id="mdoms"></div></div></section>
<div class="mecards"><section class="mecard"><div class="meh"><h3>Proving Ground by area</h3><span>problems solved</span></div><div id="mlab"></div></section>
<section class="mecard"><div class="meh"><h3>Interview practice</h3><span>scored in mock interviews</span></div><div id="miv"></div></section></div>
<section class="mecard"><div class="meh"><h3>Activity</h3><span>last 20 weeks</span></div><div id="mheat"></div></section>
<section class="mecard"><div class="meh"><h3>Next up for you</h3><span>picked from your gaps</span></div><ul id="mnext" class="menext"></ul></section>
<section class="mecard"><div class="meh"><h3>Account</h3><span>your profile and sync</span></div><div id="account"><p class="small">Checking&#8230;</p></div></section>
<section class="mecard"><div class="meh"><h3>Your data</h3><span>in this browser</span></div>
<div class="lbtns"><button class="btn-gold" id="mshare">Download my progress card</button><button class="btn-ghost2" id="mexp">Export progress</button>
<label class="btn-ghost2 mimp">Import progress<input type="file" id="mimp" accept="application/json" hidden></label><button class="btn-ghost2" id="mreset">Reset everything</button></div><p id="mmsg" class="note"></p></section>
</div></main><script type="application/json" id="me-data">{blob}</script>""" + footer())
    return ctx["page"]("Silicon Atlas · My Atlas", "Your progress in Silicon Atlas: lessons read, problems proved, interview practice, streaks and a skill map.",
                       inner, ctx["css"], ME_JS, "me.html")

ME_JS = r"""
(function(){
const M = JSON.parse(document.getElementById('me-data').textContent);
const g=k=>{ try { return JSON.parse(localStorage.getItem(k)||'null'); } catch(e){ return null; } };
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const R=g('atlas.read')||{}, LAB=g('sa-lab')||{}, IV=g('atlas.iv')||{}, DAYS=g('atlas.days')||{}, LAST=g('atlas.last'), MOCK=g('atlas.mock')||[];
const nRead=M.L.filter(l=>R[l[0]]).length, nLab=M.P.filter(p=>LAB[p[0]]).length;
// activity days: page visits, lessons read, problems solved
const act={...DAYS}; const add=t=>{ const d=new Date(t).toISOString().slice(0,10); act[d]=(act[d]||0)+1; };
Object.values(R).forEach(add); Object.values(LAB).forEach(t=>typeof t==='number'&&add(t));
const day=o=>{ const d=new Date(); d.setDate(d.getDate()-o); return d.toISOString().slice(0,10); };
let streak=0; for(let o=act[day(0)]?0:1; act[day(o)]; o++) streak++;
const sorted=Object.keys(act).sort(); let best=0, run=0, prev=null;
for (const d of sorted){ run = prev && (new Date(d)-new Date(prev))/864e5===1 ? run+1 : 1; best=Math.max(best,run); prev=d; }
const ps=document.querySelectorAll('.pstats b'); ps[0].textContent=nRead+' / '+M.L.length; ps[1].textContent=nLab+' / '+M.P.length; ps[2].textContent=streak;
// continue
const c=document.getElementById('mcont');
if (LAST){ const i=M.L.findIndex(l=>l[0]==='vol'+LAST.v+'.html#'+LAST.id); const nx=M.L.slice(i+1).find(l=>!R[l[0]]);
  c.innerHTML='<p class="mev">Volume '+LAST.v+': '+esc(M.V[LAST.v]||'')+'</p><a class="mego" href="vol'+LAST.v+'.html#'+esc(LAST.id)+'"><b>'+esc(LAST.lt)+'</b><span>'+esc(LAST.ct)+'</span></a>'+
   (nx?'<p class="mesub">Next unread: <a href="'+nx[0]+'">'+esc(nx[2])+'</a></p>':''); }
else c.innerHTML='<p>You have not opened a chapter yet. <a href="vol0.html">Start with Volume 0</a> or follow a <a href="tracks.html">track</a>.</p>';
// streak
document.getElementById('mstreak').innerHTML='<div class="mestreak"><b>'+streak+'</b><span>day'+(streak===1?'':'s')+' in a row</span></div><p class="mesub">Best: '+best+' &#183; active days: '+sorted.length+'</p>';
// skill radar
const doms=M.D.map((n,i)=>{ const ls=M.L.filter(l=>l[1]===i); return {n, tot:ls.length, r:ls.filter(l=>R[l[0]]).length}; });
const N=doms.length, cx=170, cy=170, rad=120; let grid='', axes='', pts=[];
for (const f of [.25,.5,.75,1]) grid+='<polygon points="'+doms.map((_,i)=>{ const a=-Math.PI/2+2*Math.PI*i/N; return (cx+rad*f*Math.cos(a)).toFixed(1)+','+(cy+rad*f*Math.sin(a)).toFixed(1); }).join(' ')+'" class="rg"/>';
doms.forEach((d,i)=>{ const a=-Math.PI/2+2*Math.PI*i/N, f=d.tot?Math.max(.03,d.r/d.tot):0; pts.push((cx+rad*f*Math.cos(a)).toFixed(1)+','+(cy+rad*f*Math.sin(a)).toFixed(1));
  axes+='<line x1="'+cx+'" y1="'+cy+'" x2="'+(cx+rad*Math.cos(a))+'" y2="'+(cy+rad*Math.sin(a))+'" class="ra"/><text x="'+(cx+(rad+14)*Math.cos(a))+'" y="'+(cy+(rad+14)*Math.sin(a)+4)+'" class="rt" text-anchor="'+(Math.abs(Math.cos(a))<.2?'middle':Math.cos(a)>0?'start':'end')+'">'+(i+1)+'</text>'; });
document.getElementById('mradar').innerHTML='<svg viewBox="0 0 340 340">'+grid+axes+'<polygon points="'+pts.join(' ')+'" class="rp"/></svg>';
document.getElementById('mdoms').innerHTML=doms.map((d,i)=>'<div class="mebar"><span><i>'+(i+1)+'</i>'+esc(d.n)+'</span><em>'+d.r+' / '+d.tot+'</em><b><s style="width:'+(100*d.r/Math.max(1,d.tot))+'%"></s></b></div>').join('');
// lab by track
const tr={}; M.P.forEach(p=>{ tr[p[1]]=tr[p[1]]||[0,0]; tr[p[1]][1]++; if(LAB[p[0]]) tr[p[1]][0]++; });
document.getElementById('mlab').innerHTML=Object.entries(tr).map(([t,v])=>'<div class="mebar"><span>'+esc(t)+'</span><em>'+v[0]+' / '+v[1]+'</em><b><s style="width:'+(100*v[0]/v[1])+'%"></s></b></div>').join('');
// interviews
const it={}; M.I.forEach(q=>{ it[q[1]]=it[q[1]]||[0,0,0]; it[q[1]][2]++; if(q[0] in IV){ it[q[1]][1]++; it[q[1]][0]+=IV[q[0]]; } });
const ivs=Object.values(IV), nailed=ivs.filter(x=>x===2).length;
document.getElementById('miv').innerHTML='<p class="mesub">'+ivs.length+' practised &#183; '+nailed+' nailed &#183; '+MOCK.length+' mock round'+(MOCK.length===1?'':'s')+(MOCK.length?' &#183; last '+MOCK[MOCK.length-1].pct+'%':'')+'</p>'+
  Object.entries(it).filter(([t,v])=>v[1]).map(([t,v])=>'<div class="mebar"><span>'+esc(t)+'</span><em>'+Math.round(50*v[0]/v[1])+'%</em><b><s style="width:'+(50*v[0]/v[1])+'%"></s></b></div>').join('')+
  (ivs.length?'':'<p><a href="interviews.html#mock">Take a mock interview</a> to see your scores by track.</p>');
// heatmap: 20 weeks, columns are weeks
let h='<div class="heat">'; const start=new Date(); start.setDate(start.getDate()-start.getDay()-19*7);
for (let w=0; w<20; w++){ h+='<div>'; for (let d=0; d<7; d++){ const x=new Date(start); x.setDate(start.getDate()+w*7+d); const k=x.toISOString().slice(0,10), n=act[k]||0;
  h+='<i class="h'+(n===0?0:n<3?1:n<8?2:n<20?3:4)+'" title="'+k+': '+n+'"'+(x>new Date()?' style="visibility:hidden"':'')+'></i>'; } h+='</div>'; }
document.getElementById('mheat').innerHTML=h+'</div><p class="mesub heatk">Less <i class="h0"></i><i class="h1"></i><i class="h2"></i><i class="h3"></i><i class="h4"></i> More</p>';
// next up: weakest domain lesson, weakest lab track problem, a missed interview question
const nx=[]; const wd=doms.map((d,i)=>[d.r/Math.max(1,d.tot),i]).sort((a,b)=>a[0]-b[0])[0];
const wl=M.L.find(l=>l[1]===wd[1]&&!R[l[0]]); if(wl) nx.push('<li><span>Lesson</span><a href="'+wl[0]+'">'+esc(wl[2])+'</a><em>'+esc(M.D[wd[1]])+', your least-read domain</em></li>');
const wt=Object.entries(tr).sort((a,b)=>a[1][0]/a[1][1]-b[1][0]/b[1][1])[0]; const wp=M.P.find(p=>p[1]===wt[0]&&!LAB[p[0]]&&!/-bug\d+$/.test(p[0]))||M.P.find(p=>p[1]===wt[0]&&!LAB[p[0]]);
if(wp) nx.push('<li><span>Prove</span><a href="lab.html#'+wp[0]+'">'+esc(wp[2])+'</a><em>'+esc(wt[0])+', your weakest Proving Ground area</em></li>');
const miss=Object.keys(IV).find(k=>IV[k]===0); if(miss) nx.push('<li><span>Interview</span><a href="interviews.html#'+miss+'">Question '+miss.slice(1)+'</a><em>you marked it missed</em></li>');
else nx.push('<li><span>Interview</span><a href="interviews.html#mock">Take an 8-question mock interview</a><em>timed, with a report</em></li>');
document.getElementById('mnext').innerHTML=nx.join('');
// data
const KEYS=['atlas.read','atlas.iv','atlas.days','atlas.last','atlas.mock','sa-lab','sa-lab-code'], msg=document.getElementById('mmsg');
document.getElementById('mexp').onclick=()=>{ const o={}; KEYS.forEach(k=>o[k]=g(k)); const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(o)],{type:'application/json'})); a.download='silicon-atlas-progress.json'; a.click(); };
document.getElementById('mimp').onchange=e=>{ const f=e.target.files[0]; if(!f) return; f.text().then(t=>{ try { const o=JSON.parse(t); KEYS.forEach(k=>{ if(o[k]!=null) localStorage.setItem(k, JSON.stringify(o[k])); }); location.reload(); } catch(x){ msg.textContent='That file is not a Silicon Atlas progress file.'; } }); };
document.getElementById('mreset').onclick=()=>{ if(confirm('Delete all progress stored in this browser? This cannot be undone.')){ KEYS.forEach(k=>localStorage.removeItem(k)); location.reload(); } };
// shareable card
document.getElementById('mshare').onclick=()=>{ const cv=document.createElement('canvas'); cv.width=1200; cv.height=630; const x=cv.getContext('2d');
  const gr=x.createLinearGradient(0,0,1200,630); gr.addColorStop(0,'#070f1f'); gr.addColorStop(1,'#17305a'); x.fillStyle=gr; x.fillRect(0,0,1200,630);
  x.strokeStyle='rgba(127,227,242,.08)'; for(let i=0;i<1200;i+=40){ x.beginPath(); x.moveTo(i,0); x.lineTo(i,630); x.stroke(); } for(let j=0;j<630;j+=40){ x.beginPath(); x.moveTo(0,j); x.lineTo(1200,j); x.stroke(); }
  x.fillStyle='#7fe3f2'; x.font='700 22px monospace'; x.fillText('SILICON ATLAS  ·  MY PROGRESS', 70, 90);
  x.fillStyle='#ffffff'; x.font='900 64px sans-serif'; x.fillText('From one transistor', 70, 180); x.fillStyle='#b39bff'; x.fillText('to a verified SoC', 70, 255);
  const S=[[nRead,'lessons read'],[nLab,'problems solved'],[nailed,'interview answers nailed'],[best,'best day streak']];
  S.forEach((s,i)=>{ const X=70+i*270; x.fillStyle='rgba(255,255,255,.05)'; x.fillRect(X,320,240,150); x.fillStyle='#ffd08a'; x.font='800 60px sans-serif'; x.fillText(String(s[0]),X+22,400); x.fillStyle='#b9c6dd'; x.font='500 20px sans-serif'; x.fillText(s[1],X+22,445); });
  const top=doms.slice().sort((a,b)=>b.r/Math.max(1,b.tot)-a.r/Math.max(1,a.tot)).slice(0,3).filter(d=>d.r).map(d=>d.n);
  x.fillStyle='#93a3c0'; x.font='500 22px sans-serif'; x.fillText(top.length?'Strongest: '+top.join(' · '):'Just getting started', 70, 540);
  x.fillStyle='#7fe3f2'; x.font='600 20px monospace'; x.fillText('silicon-atlas.pages.dev', 70, 585);
  cv.toBlob(b=>{ const a=document.createElement('a'); a.href=URL.createObjectURL(b); a.download='my-silicon-atlas.png'; a.click(); }); };
})();
"""

def platform_band(stats):
    """The home-page band that introduces the platform."""
    cards = [("tracks.html", "Routes", f"{len(TRACKS)} role-based routes through everything"),
             ("lab.html", "Proving Ground", f"{len(lab.all_exports())} problems, graded by formal proof in your browser"),
             ("interviews.html", "Interview Room", f"{len(interviews_data.T)} questions with model answers and follow-ups"),
             ("playground.html", "Workbench", "17 tools: simulate, prove, FSMs, time, test (ATPG, BIST), SPICE, real layouts"),
             ("start.html", "Legend", "What is here, where it lives, how teachers and teams use it")]
    return ('<section class="band platband"><div class="band-in"><div class="sechead"><span class="pillk">Learn by doing</span>'
            '<h2>More than a book: <em>a platform</em></h2><div class="diamond"><i></i></div>'
            '<p>Read the chapter, solve the problem, answer the interview question, try your own idea: all in the browser, all free.</p></div>'
            '<div class="platcards">' + "".join(f'<a href="{h}"><b>{E(t)}</b><span>{E(d)}</span></a>' for h, t, d in cards) + '</div></div></section>')

# ----------------------------------------------------------------------------- the home-page chip
def chip3d(counts):
    import random
    rnd = random.Random(7)
    cols = ["#8f6cf5", "#22b8cf", "#36c28a", "#f5a524", "#e5484d", "#6e56cf", "#0091ff"]
    cells = "".join(f'<rect x="{8 + c * 23 + rnd.randint(0, 3)}" y="{10 + r * 22}" width="{rnd.choice([10, 14, 18])}" height="14" rx="2" fill="{rnd.choice(cols)}" opacity="{rnd.choice([.55, .7, .85])}"/>'
                    for r in range(11) for c in range(11) if rnd.random() > .18)
    metal = "".join(f'<path d="M{rnd.randint(5, 250)} {y} H{rnd.randint(30, 255)} V{rnd.randint(5, 250)}" stroke="{rnd.choice(["#7fe3f2", "#c9b8ff", "#ffd08a"])}" stroke-width="{rnd.choice([1.4, 2, 2.6])}" fill="none" opacity=".85"/>'
                    for y in range(14, 250, 14))
    def wave(y, bits, col):
        d, x = f"M10 {y + 16}", 10
        for i, b in enumerate(bits):
            yy = y + (2 if b else 16); d += f" V{yy} H{x + 22}"; x += 22
        return f'<path d="{d}" stroke="{col}" stroke-width="2.2" fill="none"/>'
    waves = (wave(30, [1, 0] * 5 + [1], "#7fe3f2") + wave(80, [0, 0, 1, 1, 1, 0, 1, 0, 0, 1, 1], "#c9b8ff") + wave(130, [0, 1, 1, 0, 0, 0, 1, 1, 0, 1, 0], "#ffd08a")
             + wave(180, [1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 0], "#36c28a")
             + '<g font-family="JetBrains Mono,monospace" font-size="11" fill="#93a3c0"><text x="10" y="24">clk</text><text x="10" y="74">valid</text><text x="10" y="124">ready</text><text x="10" y="174">data</text></g>')
    code = ('<g font-family="JetBrains Mono,monospace" font-size="12.5"><text x="16" y="34" fill="#93a3c0">// prove it, do not just simulate it</text>'
            '<text x="16" y="62" fill="#c9b8ff">always_ff</text><text x="94" y="62" fill="#e6ecf7">@(posedge clk)</text>'
            '<text x="28" y="88" fill="#c9b8ff">if</text><text x="46" y="88" fill="#e6ecf7">(rst) q &lt;= 0;</text>'
            '<text x="28" y="114" fill="#c9b8ff">else if</text><text x="88" y="114" fill="#e6ecf7">(en)</text>'
            '<text x="40" y="140" fill="#e6ecf7">q &lt;= (q==9) ? 0 : q+1;</text>'
            '<text x="16" y="176" fill="#36c28a">assert property (q &lt;= 9);</text><text x="16" y="208" fill="#7fe3f2">&#10003; proved, all inputs</text></g>')
    L = [("l1", "GDS", f'<svg viewBox="0 0 260 260">{metal}</svg>'), ("l2", "Cells", f'<svg viewBox="0 0 260 260">{cells}</svg>'),
         ("l3", "Signals", f'<svg viewBox="0 0 260 260">{waves}</svg>'), ("l4", "RTL", f'<svg viewBox="0 0 260 260">{code}</svg>')]
    layers = "".join(f'<div class="ly {c}" style="--i:{i + 1}"><span class="lyl">{t}</span>{s}</div>' for i, (c, t, s) in enumerate(L))
    pins = "".join(f'<i style="--p:{k}"></i>' for k in range(12))
    stat = " &#183; ".join(f"<b>{v}</b> {k}" for k, v in counts)
    return (f'<aside class="chip3d" aria-hidden="true"><div class="cstage"><div class="die"><div class="pins t">{pins}</div><div class="pins b">{pins}</div>'
            f'<div class="pins l">{pins}</div><div class="pins r">{pins}</div><div class="dlabel">Silicon Atlas<small>RTL &#8594; GDS &#183; proved</small></div></div>{layers}</div>'
            f'<p class="cstat">{stat}</p></aside>')

# ----------------------------------------------------------------------------- the home-page die map ("Atlas")
def diemap(counts, vols):
    """The home-page hero: a die drawn as a map. Blocks are regions (one per volume), buses are roads in the gutters,
    the clock tree is a river system, a chiplet is an offshore island. Hover lights a region, click opens its volume."""
    V = {v["n"]: v for v in vols}
    # (vol, name, x, y, w, h, texture, detail)
    R = [(4, "Big core", 70, 60, 150, 130, "hatch", "pipe"),
         (1, "Little|cores", 230, 60, 100, 130, "hatch", "quad"),
         (2, "Vector|+ FPU", 340, 60, 80, 130, "hatch", "lanes"),
         (8, "NPU", 430, 60, 160, 130, "dots", "mac"),
         (5, "L2 + directory", 70, 200, 260, 80, "dots", "banks"),
         (6, "NoC hub", 340, 200, 80, 80, "cross", "hub"),
         (7, "DSP / FFT", 430, 200, 160, 80, "hatch", "fly"),
         (3, "MMU +|traps", 70, 290, 100, 70, "hatch", ""),
         (14, "Boot +|firmware", 70, 370, 100, 100, "dots", "rom"),
         (11, "Security|+ power", 180, 290, 150, 180, "cross", "key"),
         (0, "Standard|cells", 340, 290, 80, 180, "rows", ""),
         (10, "SerDes PHY", 430, 290, 160, 80, "cross", "eye"),
         (9, "Analog + PLL", 430, 380, 160, 90, "rows", "sine")]
    tint = {"hatch": "#9a7cff", "dots": "#22b8cf", "cross": "#f5a524", "rows": "#36c28a"}
    def E(s): return html.escape(str(s), quote=True)
    def detail(kind, x, y, w, h):
        cx, cy = x + w / 2, y + h / 2
        st = 'stroke="#e6ecf7" stroke-opacity=".38" fill="none" stroke-width="1.2"'
        if kind == "pipe":
            return "".join(f'<rect x="{x + 12 + i * 22}" y="{cy - 4}" width="16" height="16" rx="3" {st}/>' for i in range(6)) + \
                   "".join(f'<path d="M{x + 28 + i * 22} {cy + 4} h6" {st}/>' for i in range(5))
        if kind == "quad":
            return "".join(f'<rect x="{x + 18 + (i % 2) * 36}" y="{y + 30 + (i // 2) * 36}" width="28" height="28" rx="4" {st}/>' for i in range(4))
        if kind == "lanes":
            return "".join(f'<path d="M{x + 16 + i * 12} {y + 30} V{y + h - 30}" {st}/>' for i in range(5))
        if kind == "mac":
            return "".join(f'<circle cx="{x + 24 + c * 16}" cy="{y + 32 + r * 16}" r="2.4" fill="#7fe3f2" fill-opacity=".55"/>' for r in range(5) for c in range(8))
        if kind == "banks":
            return "".join(f'<rect x="{x + 14 + i * 40}" y="{y + 34}" width="32" height="22" rx="2" {st}/>' for i in range(6))
        if kind == "hub":
            return f'<path d="M{cx} {cy - 18} L{cx + 18} {cy} L{cx} {cy + 18} L{cx - 18} {cy} Z" {st}/><circle cx="{cx}" cy="{cy}" r="4" fill="#ffd08a"/>'
        if kind == "fly":
            return f'<path d="M{x + 20} {y + 34} L{x + 60} {y + 58} M{x + 20} {y + 58} L{x + 60} {y + 34} M{x + 70} {y + 34} L{x + 110} {y + 58} M{x + 70} {y + 58} L{x + 110} {y + 34}" {st}/>'
        if kind == "rom":
            return "".join(f'<path d="M{x + 16} {y + 40 + i * 9} h{rng}" {st}/>' for i, rng in enumerate([60, 44, 66, 38, 52]))
        if kind == "key":
            return f'<circle cx="{cx - 14}" cy="{cy + 6}" r="11" {st}/><path d="M{cx - 3} {cy + 6} H{cx + 26} M{cx + 18} {cy + 6} v8 M{cx + 26} {cy + 6} v6" {st}/>'
        if kind == "eye":
            return f'<path d="M{x + 30} {cy + 4} Q{cx} {cy - 22} {x + w - 30} {cy + 4} Q{cx} {cy + 30} {x + 30} {cy + 4} Z" {st}/>'
        if kind == "sine":
            return f'<path d="M{x + 20} {cy + 6} q15 -22 30 0 t30 0 t30 0 t30 0" {st}/>'
        return ""
    regs = []
    for n, name, x, y, w, h, tex, det in R:
        v = V.get(n, {}); title = v.get("title", name); sub = v.get("sub", "")
        regs.append(f'<a class="reg" href="vol{n}.html" data-v="{n}" data-t="{E(title)}" data-s="{E(sub[:118] + ("…" if len(sub) > 118 else ""))}" aria-label="Volume {n}: {E(title)}">'
                    f'<rect class="rf" x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="url(#t-{tex})" stroke="{tint[tex]}"/>'
                    f'{detail(det, x, y, w, h)}'
                    + "".join(f'<text class="rn" x="{x + 10}" y="{y + 21 + i * 14}">{E(t.upper())}</text>' for i, t in enumerate(name.split("|")))
                    + f'<text class="rv" x="{x + w - 10}" y="{y + h - 10}" text-anchor="end">VOL {n}</text></a>')
    # roads (buses) in the gutters, and the packets that travel them
    roads = ["M65 195 H595", "M65 285 H595", "M225 55 V285", "M335 55 V475", "M425 55 V475", "M175 285 V475"]
    road = "".join(f'<path d="{d}"/>' for d in roads)
    pk = "".join(f'<circle r="2.6" fill="{c}"><animateMotion dur="{t}s" repeatCount="indefinite" path="{d}" begin="{b}s"/></circle>'
                 for d, c, t, b in [(roads[0], "#ffd08a", 7, 0), (roads[1], "#7fe3f2", 9, -3), (roads[3], "#c9b8ff", 6, -1), (roads[4], "#ffd08a", 8, -4),
                                    ("M595 195 H65", "#7fe3f2", 11, -6), ("M335 475 V55", "#36c28a", 10, -2)])
    # clock tree: an H-tree "river system" from the PLL
    def H(cx, cy, s, d):
        if d == 0: return ""
        p = f"M{cx - s} {cy - s / 2} V{cy + s / 2} M{cx + s} {cy - s / 2} V{cy + s / 2} M{cx - s} {cy} H{cx + s} "
        return p + "".join(H(cx + dx * s, cy + dy * s / 2, s / 2, d - 1) for dx in (-1, 1) for dy in (-1, 1))
    clock = f'<path d="M510 425 C470 425 400 320 330 265 {H(330, 265, 130, 3)}"/>'
    grid = "".join(f'<path d="M{x} 48 V482"/>' for x in range(98, 602, 48)) + "".join(f'<path d="M58 {y} H602"/>' for y in range(84, 482, 48))
    cols = "ABCDEFGHIJK"
    coords = "".join(f'<text x="{82 + i * 48}" y="22" text-anchor="middle">{cols[i]}</text>' for i in range(11)) + \
             "".join(f'<text x="22" y="{70 + i * 48}" text-anchor="middle">{i + 1}</text>' for i in range(9))
    pads = "".join(f'<rect x="{x}" y="34" width="10" height="9" rx="1.5"/><rect x="{x}" y="487" width="10" height="9" rx="1.5"/>' for x in range(64, 600, 22)) + \
           "".join(f'<rect x="44" y="{y}" width="9" height="10" rx="1.5"/><rect x="607" y="{y}" width="9" height="10" rx="1.5"/>' for y in range(56, 476, 22))
    v12, v15, v16 = V.get(12, {}), V.get(15, {}), V.get(16, {})
    svg = f'''<svg class="dmap" viewBox="0 0 720 520" role="img" aria-label="A chip die drawn as a map: each region opens a volume">
<defs>
 <pattern id="t-hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#9a7cff" fill-opacity=".10"/><path d="M0 0 V8" stroke="#9a7cff" stroke-opacity=".28" stroke-width="1.4"/></pattern>
 <pattern id="t-dots" width="7" height="7" patternUnits="userSpaceOnUse"><rect width="7" height="7" fill="#22b8cf" fill-opacity=".10"/><circle cx="3.5" cy="3.5" r="1.1" fill="#7fe3f2" fill-opacity=".45"/></pattern>
 <pattern id="t-cross" width="9" height="9" patternUnits="userSpaceOnUse"><rect width="9" height="9" fill="#f5a524" fill-opacity=".09"/><path d="M0 4.5 H9 M4.5 0 V9" stroke="#ffd08a" stroke-opacity=".22"/></pattern>
 <pattern id="t-rows" width="12" height="10" patternUnits="userSpaceOnUse"><rect width="12" height="10" fill="#36c28a" fill-opacity=".10"/><rect x="1" y="2" width="5" height="6" fill="#36c28a" fill-opacity=".35"/><rect x="7" y="2" width="3" height="6" fill="#36c28a" fill-opacity=".22"/></pattern>
 <pattern id="t-fine" width="5" height="5" patternUnits="userSpaceOnUse"><path d="M0 2.5 H5" stroke="#7fe3f2" stroke-opacity=".5" stroke-width=".6"/><path d="M2.5 0 V5" stroke="#c9b8ff" stroke-opacity=".35" stroke-width=".6"/></pattern>
 <radialGradient id="pg"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>
 <mask id="probe"><rect width="720" height="520" fill="#000"/><circle id="dm-probe" cx="-200" cy="-200" r="70" fill="url(#pg)"/></mask>
 <filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<g class="coords">{coords}</g>
<a class="reg ring" href="vol12.html" data-v="12" data-t="{E(v12.get('title', ''))}" data-s="{E(v12.get('sub', '')[:118])}…" aria-label="Volume 12: pad ring">
 <rect x="40" y="30" width="580" height="470" rx="14" class="die"/><g class="pads">{pads}</g></a>
<g class="lay lay-grid" data-l="13">{grid}</g>
<g class="lay lay-roads" data-l="18"><g class="road">{road}</g><g class="lane">{road}</g></g>
<g class="lay lay-clock" data-l="19">{clock}</g>
{"".join(regs)}
<g class="pk">{pk}</g>
<rect x="58" y="48" width="544" height="434" fill="url(#t-fine)" mask="url(#probe)" pointer-events="none"/>
<a class="reg isle" href="vol15.html" data-v="15" data-t="{E(v15.get('title', ''))}" data-s="{E(v15.get('sub', '')[:118])}…" aria-label="Volume 15: chiplet isle">
 <path class="ferry" d="M620 120 C640 120 640 96 652 96"/>
 <rect class="rf" x="652" y="62" width="58" height="70" rx="8" fill="url(#t-dots)" stroke="#22b8cf"/>
 <text class="rn" x="681" y="146" text-anchor="middle">CHIPLET</text><text class="rv" x="681" y="158" text-anchor="middle">VOL 15</text></a>
<a class="reg compass" href="vol16.html" data-v="16" data-t="{E(v16.get('title', ''))}" data-s="{E(v16.get('sub', '')[:118])}…" aria-label="Volume 16: practice">
 <g transform="translate(676 448)"><circle r="26" class="cr"/><path d="M0 -24 L5 0 L0 24 L-5 0 Z" class="cn"/><path d="M-24 0 L0 -4 L24 0 L0 4 Z" class="ce"/>
 <text y="-30" text-anchor="middle" class="rn">N</text><text y="44" text-anchor="middle" class="rv">VOL 16</text></g></a>
<g class="pin" transform="translate(380 420)"><path d="M0 0 C-9 -12 -9 -24 0 -26 C9 -24 9 -12 0 0 Z"/><circle cy="-17" r="3.4" fill="#0b1a33"/>
 <text x="0" y="16" text-anchor="middle" class="pint">START</text></g>
</svg>'''
    legend = [(18, "Roads", "buses and protocols", "roads"), (19, "Rivers", "the clock tree", "clock"), (13, "Grid", "placement and routing", "grid"),
              (17, "Probe", "move the mouse: verification", "probe")]
    leg = "".join(f'<a href="vol{n}.html" class="lg lg-{k}" data-l="{k}"><i></i><b>{E(t)}</b><span>{E(d)} · Vol {n}</span></a>' for n, t, d, k in legend)
    stat = " &#183; ".join(f"<b>{v}</b> {k}" for k, v in counts)
    js = r'''<script>(function(){const w=document.querySelector('.dmapw');if(!w)return;const s=w.querySelector('svg'),tip=w.querySelector('.dtip'),pr=s.querySelector('#dm-probe');
const red=matchMedia('(prefers-reduced-motion: reduce)').matches;
try{const L=JSON.parse(localStorage.getItem('atlas.last')||'null');const r=L&&s.querySelector('.reg[data-v="'+L.v+'"] .rf');const pin=s.querySelector('.pin');
 if(r&&pin){const b=r.getBBox();pin.setAttribute('transform','translate('+(b.x+b.width/2)+' '+(b.y+b.height-14)+')');pin.querySelector('.pint').textContent='YOU ARE HERE';
 const a=w.querySelector('.dhead span+span');if(a)a.textContent='last read: Vol '+L.v;}}catch(e){}if(red&&s.pauseAnimations)s.pauseAnimations();
function pt(e){const p=s.createSVGPoint();p.x=e.clientX;p.y=e.clientY;return p.matrixTransform(s.getScreenCTM().inverse());}
s.addEventListener('pointermove',e=>{const q=pt(e);pr.setAttribute('cx',q.x);pr.setAttribute('cy',q.y);
 const r=e.target.closest('.reg');if(r){tip.innerHTML='<small>Volume '+r.dataset.v+'</small><b>'+r.dataset.t+'</b><span>'+r.dataset.s+'</span><em>Open &#8594;</em>';tip.hidden=false;
 const b=w.getBoundingClientRect();let x=e.clientX-b.left+18,y=e.clientY-b.top+18;if(x>b.width-250)x=e.clientX-b.left-258;tip.style.left=x+'px';tip.style.top=y+'px';}else tip.hidden=true;});
s.addEventListener('pointerleave',()=>{tip.hidden=true;pr.setAttribute('cx',-200);});
w.querySelectorAll('.lg').forEach(a=>{a.addEventListener('mouseenter',()=>w.dataset.hl=a.dataset.l);a.addEventListener('mouseleave',()=>delete w.dataset.hl);
 a.addEventListener('focus',()=>w.dataset.hl=a.dataset.l);a.addEventListener('blur',()=>delete w.dataset.hl);});})();</script>'''
    return (f'<aside class="dmapw"><div class="dhead"><span>SILICON ATLAS &#183; SHEET 1</span><span>one die, twenty-four volumes</span></div>{svg}'
            f'<div class="dtip" hidden></div><div class="dleg">{leg}</div><p class="cstat">{stat}</p></aside>{js}')
