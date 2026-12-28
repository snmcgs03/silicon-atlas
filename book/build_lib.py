#!/usr/bin/env python3
"""build.py : build the Silicon Atlas site: index.html (catalogue) + one self-contained page per volume.

Sources: book/volN/*.html (concatenated in name order), book/catalog.py (the topic map).

Custom tags in the parts:
  <part n="I" title="...">text</part>
  <chapter id="formats" title="...">  ...  </chapter>      (numbered in order)
  <fig name="datapath">caption</fig>                        (drawn by figs.py)
  <bits t="title" f="funct7:7:0000000|rs2:5|rs1:5|funct3:3:000|rd:5|opcode:7:0110011"/>
  <asm [run] [expect="a1=55"] [nocheck] [march="rv32imac"]>assembly</asm>
                     assembled with llvm-mc; 'run' blocks executed in rv.js (RV32I only)
  <asm qemu [xlen="64"] [march=...] [vlen="256"] expect="a0=3,fa0=0x40490fdb">
                     built with clang and executed on QEMU user mode (tools/qrun.py)
  <a href="@id">     cross-reference to any chapter/section id in any volume
  <code lang="c|sh|sv|text" [cap="file name"]>text</code>
  <include src="rtl/rv_alu.sv"/>                           (file from the repository, verbatim)
Every check failure stops the build.
"""
import re, sys, html, subprocess, json, pathlib
import figs
import figs2  # registers the Volume 2-4 figures
import figs0  # Volume 0 figures (read book/data/*.json)
import figs7  # Volume 7: DSP and communications
import figs8  # Volume 8: accelerators
import figs9  # Volume 9: analog
import figs10  # Volume 10: interfaces
import figs11  # Volume 11: power, security, safety
import figs12  # Volume 12: physical design
import figs13  # Volume 13: EDA algorithms
import figs15  # Volume 15: emerging hardware
import figs_integ  # integration and sign-off additions
import figs16  # Volume 16: practice
import figs3  # Volumes 4-6: prediction, caches, OoO, coherence, AXI, L2, debug, quad SPI
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
import qrun

HERE = pathlib.Path(__file__).parent
CUR_MARCH = ["rv32i_zicsr"]
REPO = HERE.parent
GH = "https://github.com/snmcgs03/silicon-atlas"
GH_BLOB, GH_TREE = GH + "/blob/main/", GH + "/tree/main/"
CLS = {"opcode": "op", "rd": "rd", "rs1": "rs1", "rs2": "rs2", "funct3": "f3", "funct7": "f7"}
problems = []

def field_cls(name, forced):
    if forced: return forced
    n = name.split("[")[0].strip().lower()
    if n in CLS: return CLS[n]
    if n.startswith(("imm", "csr", "offset", "shamt", "zimm", "uimm")): return "imm"
    return "zero"

def bits(m):
    a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
    def parse(x):
        t = x.split(":")
        for i in range(1, len(t)):
            name = ":".join(t[:i])
            if t[i].isdigit() and name.count("[") == name.count("]"):
                return [name] + t[i:]
        raise ValueError("bad field " + x)
    fs = [parse(x) for x in re.split(r"\|(?![^\[]*\])", a["f"])]
    total = sum(int(x[1]) for x in fs)
    out = ['<div class="bits">']
    if a.get("t"): out.append(f'<div class="title">{a["t"]}</div>')
    out.append(f'<div class="grid" style="--n:{total}">')
    hi = total - 1; pos = []; cells = []; vals = []; anyval = False
    for i, x in enumerate(fs):
        name, w = x[0], int(x[1]); val = x[2] if len(x) > 2 else ""; forced = x[3] if len(x) > 3 else ""
        lo = hi - w + 1
        pos.append(f'<div class="pos" style="grid-column:span {w}"><span>{hi}</span><span>{"" if w == 1 else lo}</span></div>')
        edge = (" first" if i == 0 else "") + (" last" if i == len(fs) - 1 else "")
        cells.append(f'<div class="fld {field_cls(name, forced)}{edge}" style="grid-column:span {w}">{html.escape(name)}</div>')
        vals.append(f'<div class="val" style="grid-column:span {w}">{html.escape(val)}</div>'); anyval |= bool(val)
        hi = lo - 1
    out += pos + cells + (vals if anyval else [])
    out.append("</div></div>")
    return "".join(out)

def hl_asm(src):
    out = []
    for line in src.split("\n"):
        code, sep, com = line.partition("#")
        code = html.escape(code)
        code = re.sub(r'^(\s*)([A-Za-z_.][\w.]*:)', r'\1<span class="l">\2</span>', code)
        code = re.sub(r'^((?:\s*<span class="l">[^<]*</span>)?\s*)(\.?[a-z][\w.]*)', r'\1<span class="k">\2</span>', code, count=1)
        out.append(code + (f'<span class="c">#{html.escape(com)}</span>' if sep else ""))
    return "\n".join(out)

def hl_generic(src, lang):
    s = html.escape(src)
    if lang in ("c", "sv"):
        s = re.sub(r'(//[^\n]*)', r'<span class="c">\1</span>', s)
        s = re.sub(r'(/\*.*?\*/)', r'<span class="c">\1</span>', s, flags=re.S)
    elif lang in ("sh", "ld", "make"):
        s = re.sub(r'(^|\s)(#[^\n]*)', r'\1<span class="c">\2</span>', s)
    return s

def dedent(t):
    t = t.strip("\n")
    lines = t.split("\n")
    ind = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    return "\n".join(l[ind:] for l in lines)

def wrap(inner, cap="", src=None, lines=None):
    gh = ""
    if src:
        frag = f"#L{lines[0]}-L{lines[1]}" if lines else ""
        gh = f'<a class="gh" href="{GH_BLOB}{src}{frag}" target="_blank" rel="noopener" title="Open this file on GitHub">GitHub &#8599;</a>'
    return (f'<div class="codewrap"><div class="cap"><span>{html.escape(cap)}</span>{gh}<button class="copy" type="button">Copy</button></div>'
            f'<pre class="code">{inner}</pre></div>')

asm_blocks = []
def asm(m):
    attrs, body = m.group(1), dedent(html.unescape(m.group(2)))
    a = dict(re.findall(r'(\w+)="([^"]*)"', attrs))
    flags = set(re.sub(r'\w+="[^"]*"', "", attrs).split())
    a.setdefault("march", CUR_MARCH[0])
    asm_blocks.append((body, flags, a))
    cap = a.get("cap", "")
    if "qemu" in flags and not cap:
        vl = a.get("vlen", "")
        cap = ("runs on QEMU (" + ("RV64" if a.get("xlen") == "64" else "RV32") + (", VLEN = " + vl.replace(",", ", ") if vl else "") + ")"
               + (" · checked: " + a["expect"].replace(",", ", ") if a.get("expect") else ""))
    return wrap(hl_asm(body), cap)

def code(m):
    a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
    return wrap(hl_generic(dedent(html.unescape(m.group(2))), a.get("lang", "text")), a.get("cap", ""))

def include(m):
    a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
    p = REPO / a["src"]
    text = full = p.read_text().rstrip("\n")
    span = None
    lang = "sv" if p.suffix in (".sv", ".v", ".x", ".scala") else "c" if p.suffix in (".c", ".h") else "asm" if p.suffix == ".S" else "sh"
    if a.get("lines"):                                   # lines="12-40": an excerpt
        lo, hi = map(int, a["lines"].split("-")); text = "\n".join(text.split("\n")[lo-1:hi]); span = (lo, hi)
    if a.get("from"):                                    # from="text" to="text": an excerpt by markers
        ls = text.split("\n"); fm, to = html.unescape(a["from"]), html.unescape(a.get("to", "\0"))
        i = next((k for k, l in enumerate(ls) if fm in l), None)
        j = next((k for k in range(i or 0, len(ls)) if to in ls[k]), None) if i is not None else None
        if i is None or j is None:
            problems.append(f"include {a['src']}: marker not found ({a['from']!r} .. {a.get('to')!r})"); text = ""
        else: text = "\n".join(ls[i:j+1]); span = (i + 1, j + 1)
    if lang == "asm":
        # an excerpt is checked by assembling the whole file it comes from
        asm_blocks.append((full, {"nocheck"} if a.get("nocheck") else set(), {"march": a.get("march", CUR_MARCH[0])}))
        return wrap(hl_asm(text), a["src"], a["src"], span)
    return wrap(hl_generic(text, lang), a["src"], a["src"], span)

def mattr(march):
    """rv32imac_zicsr_zba -> ('riscv32', '+m,+a,+c,+zicsr,+zba')"""
    xl = "riscv64" if march.startswith("rv64") else "riscv32"
    first, *rest = march[4:].split("_")
    letters = set(first.replace("g", "imafd"))
    feats = [f"+{c}" for c in sorted(letters - {"i", "e"})] + [f"+{x}" for x in rest if x]
    if "g" in first: feats += ["+zicsr", "+zifencei"]
    return xl, ",".join(feats) or "+zicsr"

def enc(m):
    """<enc i="add a0, a1, a2" [march=..]/> -> the instruction word as assembled by llvm-mc (2 or 4 bytes)"""
    src = html.unescape(m.group(1)); march = m.group(2) or CUR_MARCH[0]
    xl, at = mattr(march)
    r = subprocess.run(f"llvm-mc -triple={xl} -mattr={at} -filetype=obj | llvm-objdump -d -M no-aliases - | tail -1", shell=True, input=src, text=True, capture_output=True)
    mm = re.search(r":\s+((?:[0-9a-f]{2} )+)", r.stdout)
    if not mm: problems.append("enc: cannot assemble " + src); return "?"
    return "0x" + "".join(reversed(mm.group(1).split()))

def fig(m):
    name, cap = m.group(1), m.group(2).strip()
    return f'<figure><div class="figwrap">{figs.FIGS[name]()}</div><figcaption>{cap}</figcaption></figure>'

def check_asm():
    import os
    n_ok = n_run = n_q = 0
    for body, flags, a in asm_blocks:
        if "nocheck" in flags: continue
        if "qemu" in flags:
            xlen = int(a.get("xlen", "32"))
            march = a.get("march") if a.get("march", "").startswith(f"rv{xlen}") else None
            for vl in a.get("vlen", "128").split(","):
                out = qrun.run(body, xlen, march, int(vl))
                if "error" in out: problems.append(f"qemu block fails (VLEN={vl}): " + out["error"] + "\n" + body[:300]); break
                for kv in filter(None, a.get("expect", "").split(",")):
                    k, v = (t.strip() for t in kv.split("=")); v = int(v, 0); got = out.get(k)
                    if got is None: problems.append(f"qemu block: no register {k}"); continue
                    if k.startswith("f"):
                        if v < 2**16 and a.get("half"): got &= 0xFFFF
                        elif v < 2**32: got &= 0xFFFFFFFF          # a single in a NaN-boxed register
                    else:
                        got &= (1 << xlen) - 1; v &= (1 << xlen) - 1
                    if got != v:
                        problems.append(f"qemu block (VLEN={vl}): expected {k}={hex(v)}, got {hex(got)}\n" + body[:300])
            n_q += 1; continue
        xl, at = mattr(a.get("march", "rv32i_zicsr"))
        r = subprocess.run(["llvm-mc", f"-triple={xl}", f"-mattr={at}", "-filetype=obj", "-o", os.devnull], input=body, text=True, capture_output=True)
        if r.returncode != 0:
            problems.append("assembly block does not assemble:\n" + body[:300] + "\n" + r.stderr[:400]); continue
        n_ok += 1
        if "run" in flags:
            js = ("const RV=require(%s);const p=RV.assemble(%s);if(p.errors.length){console.log(JSON.stringify({err:p.errors[0].message+' line '+p.errors[0].line}));}"
                  "else{const m=new RV.Machine(p);m.run(200000);const o={halt:m.reason};RV.ABI.forEach((n,i)=>o[n]=m.x[i]);console.log(JSON.stringify(o));}"
                  % (json.dumps(str(HERE / "js" / "rv.js")), json.dumps(body)))
            out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True).stdout)
            if "err" in out: problems.append("run block fails in rv.js: " + out["err"] + "\n" + body[:200]); continue
            for kv in filter(None, a.get("expect", "").split(",")):
                k, v = kv.split("="); v = int(v, 0)
                if out[k.strip()] != (v if v < 2**31 else v - 2**32):
                    problems.append(f"run block: expected {k}={v}, got {out[k.strip()]}\n" + body[:200])
            n_run += 1
    return n_ok, n_run, n_q
