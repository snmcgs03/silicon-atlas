"""Proving Ground: turn book/lab_problems.py into the graded problem set the browser runs.

Each problem becomes a list of Yosys jobs. A job is {files, script, expect}; the browser (and
tools/lab/validate.mjs, which runs the same WebAssembly Yosys) adds the reader's file and runs it.
"""
import base64, html, json, re
from lab_problems import PROBLEMS

KINDS = {"implement": "Implement", "fix": "Fix", "debug": "Debug", "optimize": "Optimise", "verify": "Verify"}
LEVELS = {1: "Easy", 2: "Medium", 3: "Hard"}

def b64(s): return base64.b64encode(s.encode()).decode()

def _equiv(p):
    top = p["top"]
    s = ["read_verilog -sv gold.v", f"rename {top} __gold", "read_verilog -sv dut.v", f"rename {top} __gate",
         "proc", "memory", "flatten", "opt_clean", "async2sync",
         "miter -equiv -flatten -make_outputs -ignore_gold_x __gold __gate __miter", "hierarchy -top __miter"]
    if p.get("rst"):
        r, v = p["rst"]
        hold = "".join(f" -set-at {t} in_{r} {1 - v}" for t in range(2, p["cycles"] + 1))
        s.append(f"sat -verify -prove trigger 0 -seq {p['cycles']} -set-at 1 in_{r} {v}{hold} -prove-skip 1 -set-init-zero -show-ports __miter")
    else:
        s.append("sat -verify -prove trigger 0 -show-ports __miter")
    return "\n".join(s) + "\n"

def _stat(top):
    return f"read_verilog -sv dut.v\nsynth -flatten -noabc -top {top}\nopt -full\nopt_clean -purge\nstat\n"

def _vtop(p):
    conns = ", ".join(f".{x.strip()}({x.strip()})" for x in p["ports"].split(","))
    return (f"module __top({p['inputs']});\n  {p['wires']}\n  {p['top']} u_dut({conns});\n"
            f"  {p['top']}_chk u_chk({conns});\nendmodule\n")

def _vscript(p):
    r, v = p["rst"]
    return ("read_verilog -sv -formal design.v\nread_verilog -sv -formal chk.v\nread_verilog -sv -formal top.v\n"
            "prep -top __top -flatten\nasync2sync\n"
            f"sat -verify -prove-asserts -set-assumes -seq {p['cycles']} -set-at 1 {r} {v}"
            + "".join(f" -set-at {t} {r} {1 - v}" for t in range(2, p["cycles"] + 1))
            + " -prove-skip 1 -set-init-zero -show-ports __top\n")

def jobs(p):
    """The jobs that grade the reader's file (name in p['userfile'])."""
    if p["kind"] == "verify":
        top = b64(_vtop(p)); sc = _vscript(p)
        out = [dict(label="Holds on the correct design", files={"design.v": b64(p["design"]), "top.v": top}, script=sc, expect="pass")]
        for i, m in enumerate(p["mutants"], 1):
            out.append(dict(label=f"Catches hidden bug {i}", files={"design.v": b64(m), "top.v": top}, script=sc, expect="fail"))
        return out
    return [dict(label="Equivalent to the specification" + (f" for every input sequence, {p['cycles']} cycles from reset" if p.get("rst") else " for every input"),
                 files={"gold.v": b64(p["ref"])}, script=_equiv(p), expect="pass")]

def tieoff(src):
    """A starter with no logic is a black box to Yosys; tie every output to 0 so it elaborates (and fails)."""
    if re.search(r"\b(assign|always|always_ff|always_comb)\b", src): return src
    outs = []
    for m in re.finditer(r"output\s+logic\s*(?:signed\s*)?(\[[^\]]*\])?\s*([\w\s,]+?)(?=\n|\)|$)", src):
        outs += [x.strip() for x in m.group(2).split(",") if x.strip() and not x.strip().startswith(("input", "output"))]
    body = "  // your design here (the lines below only tie the outputs off)\n" + "".join(f"  assign {o} = '0;\n" for o in outs)
    return src.replace("endmodule", body + "endmodule", 1)

def export(p):
    d = dict(id=p["id"], title=p["title"], track=p["track"], area=p["area"], kind=p["kind"], kindl=KINDS[p["kind"]],
             level=p["level"], levell=LEVELS[p["level"]], top=p["top"], spec=p["spec"], starter=tieoff(p["starter"]),
             hint=p.get("hint", ""), ch=p.get("ch", ""), userfile="chk.v" if p["kind"] == "verify" else "dut.v",
             design=p.get("design", ""), jobs=jobs(p))
    if p["kind"] == "optimize":
        d["stat"] = dict(script=_stat(p["top"]), target=p["target"])
    return d

def validation_set():
    """Everything tools/lab/validate.mjs must check: (problem, user file, expected verdict per job, stat?)."""
    out = []
    for p in PROBLEMS:
        uf = "chk.v" if p["kind"] == "verify" else "dut.v"
        js = jobs(p)
        good = p["sol"] if p["kind"] == "verify" else p["ref"]
        out.append(dict(id=p["id"], what="solution", file=uf, src=b64(good), jobs=js, expect=[j["expect"] for j in js],
                        stat=_stat(p["top"]) if p["kind"] == "optimize" else None))
        # the starter must not pass: at least one job must miss its expectation
        out.append(dict(id=p["id"], what="starter", file=uf, src=b64(tieoff(p["starter"])), jobs=js, expect=[j["expect"] for j in js],
                        stat=_stat(p["top"]) if p["kind"] == "optimize" else None))
    return out

# ----------------------------------------------------------------------------- generated debug problems
import pathlib as _pl
_GEN = _pl.Path(__file__).with_name("lab_generated.json")
GENERATED = json.loads(_GEN.read_text()) if _GEN.exists() else []

def generated():
    """Debug problems made by tools/lab/mutate.py: a reference design with one proven bug."""
    byid = {p["id"]: p for p in PROBLEMS}; n = {}; out = []
    for g in GENERATED:
        b = byid.get(g["base"])
        if not b: continue
        n[b["id"]] = n.get(b["id"], 0) + 1
        out.append(dict(id=f'{b["id"]}-bug{n[b["id"]]}', title=f'{b["title"]}: bug {n[b["id"]]}', track=b["track"], area=b["area"],
                        kind="debug", kindl="Debug", level=min(3, b["level"] + (1 if g["op"] in ("const", "bit", "not-cond") else 0)),
                        base=b["id"], starter=g["src"], line=g["line"], desc=g["desc"]))
    for o in out: o["levell"] = LEVELS[o["level"]]
    return out

def all_exports():
    """Everything the Lab page needs. Debug problems carry only what differs from their base problem."""
    return [export(p) for p in PROBLEMS] + [dict(g, hint=f"Exactly one thing is wrong: {g['desc']}. Find it from the failing trace before you look for it line by line.",
                                                 hint2=f"It is on line {g['line']}.") for g in generated()]
