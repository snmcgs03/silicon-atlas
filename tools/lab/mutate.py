#!/usr/bin/env python3
"""Generate Proving Ground 'Debug' problems by mutating the reference designs.

Each candidate is a reference design with exactly one realistic bug (an operator, a constant, a
condition, a bit index, a shift direction). A candidate becomes a problem only if Yosys proves it
DIFFERENT from the reference (the grader shows a counterexample) within the time limit; mutants
that are equivalent, do not elaborate, or are slow to refute are dropped.
Writes book/lab_generated.json, which book/lab.py turns into problems.
usage: YOWASP=/path/to/@yowasp/yosys/gen/bundle.js python3 tools/lab/mutate.py
"""
import json, os, pathlib, re, subprocess, sys
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "book"))
import lab
from lab_problems import PROBLEMS

PER_DESIGN = 64          # at most this many debug problems per reference design
SLOW_MS = 15000          # drop mutants whose refutation takes longer than this

# (name, regex, replacement-function, description shown as a level-2 hint)
def _swap(a, b): return lambda m: b if m.group(0) == a else a
OPS = [
    ("plus-minus", r"(?<![+\-\[:\w'])[+-](?![+\-:=])(?=\s*[\w(])", _swap("+", "-"), "an arithmetic operator"),
    ("eq-ne", r"==|!=", _swap("==", "!="), "an equality test"),
    ("lt-le", r"(?<![<=!])<(?![<=])|(?<=[\s\w)])<=(?=\s*[\w(]+\s*[);?&|])", None, "a comparison"),
    ("gt-ge", r"(?<![>=-])>(?![>=])|>=", _swap(">", ">="), "a comparison"),
    ("and-or", r"(?<![&|])&(?![&|])|(?<![&|])\|(?![&|])", _swap("&", "|"), "a bitwise operator"),
    ("land-lor", r"&&|\|\|", _swap("&&", "||"), "a logical operator"),
    ("xor-or", r"(?<!~)\^(?!~)", lambda m: "|", "an XOR"),
    ("shift", r"<<|>>(?!>)", _swap("<<", ">>"), "a shift direction"),
    ("const", r"(?<![\w'.\[:])(\d+)(?![\w'\]:])", None, "a constant"),
    ("bit", r"\[(\d+)\]", None, "a bit index"),
    ("sized-bit", r"1'b[01]", _swap("1'b0", "1'b1"), "a single-bit constant"),
    ("not-cond", r"\bif \(", lambda m: "if (!", "a condition"),
    ("sized-const", r"(\d+)'([dh])([0-9a-fA-F]+)", None, "a sized constant (a reset value or a limit)"),
    ("drop-else", r"\belse\s+(?:begin\b)?", None, "a missing else (two actions where there should be one)"),
    ("swap-arms", r"\?\s*([\w\[\]':]+)\s*:\s*([\w\[\]':]+)", None, "swapped branches of a ?: choice"),
    ("bitwise-not", r"~(?=[\w(])", lambda m: "", "a missing inversion"),
    ("to-xor", r"(?<![&|~])[&|](?![&|=])", lambda m: "^", "a bitwise operator"),
    ("flip-cmp", r"(?<![<>=!-])>(?![>=])", lambda m: "<", "a comparison direction"),
    ("eq-ge", r"==", lambda m: ">=", "an equality test"),
    ("const-up", r"(?<![\w'.\[:])(\d+)(?![\w'\]:])", None, "a constant"),
    ("sized-down", r"(\d+)'([dh])([0-9a-fA-F]+)", None, "a sized constant (a reset value or a limit)"),
    ("bit-up", r"\[(\d+)\]", None, "a bit index"),
    ("swap-sub", r"\b(\w+)\s*-\s*(\w+)\b(?!\s*[\[(:])", None, "swapped operands of a subtraction"),
]

def mutants(src, top):
    """Yield (op, description, mutated source, line number) for every single-site mutation."""
    body_start = src.index(");") + 2 if ");" in src else 0     # leave the port list alone
    for name, rx, fn, desc in OPS:
        for m in re.finditer(rx, src[body_start:]):
            a, b = m.start() + body_start, m.end() + body_start
            tok = src[a:b]
            if name == "lt-le":
                if tok == "<": rep = "<="
                else: continue                                    # never touch '<=' (it is usually a non-blocking assignment)
                # skip if this '<' is part of a non-blocking assignment context
                if re.match(r"\s*=", src[b:b + 2]): continue
            elif name == "const":
                n = int(tok)
                if n > 1000: continue
                rep = str(n + 1) if n < 2 else str(n - 1)
            elif name == "const-up":
                n = int(tok)
                if n > 1000 or n < 2: continue
                rep = str(n + 1)
            elif name == "sized-down":
                w, base, v = m.group(1), m.group(2), m.group(3)
                n = int(v, 16 if base == "h" else 10); mx = (1 << int(w)) - 1
                if n == 0 or n == mx: continue
                nn = n - 1                                   # the opposite direction of sized-const
                rep = f"{w}'{base}{nn:x}" if base == "h" else f"{w}'{base}{nn}"
            elif name == "bit-up":
                n = int(m.group(1))
                if n == 0: continue
                rep = f"[{n + 1}]"
            elif name == "swap-sub":
                if m.group(1).isdigit() and m.group(2).isdigit(): continue
                rep = f"{m.group(2)} - {m.group(1)}"
            elif name == "sized-const":
                w, base, v = m.group(1), m.group(2), m.group(3)
                n = int(v, 16 if base == "h" else 10); mx = (1 << int(w)) - 1
                nn = n + 1 if n < mx else n - 1
                rep = f"{w}'{base}{nn:x}" if base == "h" else f"{w}'{base}{nn}"
            elif name == "drop-else":
                if tok.strip().endswith("begin"): continue          # keep it simple: only single-statement else
                rep = ""
            elif name == "swap-arms":
                rep = f"? {m.group(2)} : {m.group(1)}"
            elif name == "bit":
                n = int(m.group(1)); rep = f"[{n + 1 if n == 0 else n - 1}]"
            elif name == "not-cond":
                rep = "if (!"
                # wrap the whole condition: find the matching ')'
                depth, i = 1, b
                while i < len(src) and depth:
                    depth += {"(": 1, ")": -1}.get(src[i], 0); i += 1
                cond = src[b:i - 1]
                out = src[:a] + "if (!(" + cond + "))" + src[i:]
                yield name, desc, out, src[:a].count("\n") + 1
                continue
            else:
                rep = fn(m)
            if rep == tok: continue
            out = src[:a] + rep + src[b:]
            yield name, desc, out, src[:a].count("\n") + 1

def pretty(src):
    """References are written compactly; give the reader one statement per line where it is safe."""
    s = src.replace("; ", ";\n  ").replace("  end ", "  end\n  ")
    return re.sub(r"\n\s*\n", "\n", s)

def main():
    cands = []
    for p in PROBLEMS:
        if p["kind"] == "verify": continue
        src = pretty(p["ref"])
        seen = set()
        for op, desc, mut, line in mutants(src, p["top"]):
            key = re.sub(r"\s+", "", mut)
            if key in seen or key == re.sub(r"\s+", "", src): continue
            seen.add(key)
            cands.append(dict(base=p["id"], op=op, desc=desc, line=line, src=mut))
    print(f"{len(cands)} candidate mutants", file=sys.stderr)
    # run them through the grader: the reference job, with the mutant as the reader's file; it must FAIL
    byid = {p["id"]: p for p in PROBLEMS}
    tmp = REPO / "build" / "lab"; tmp.mkdir(parents=True, exist_ok=True)
    cache = {}
    cf = tmp / "mut_cache.json"
    if cf.exists(): cache = json.loads(cf.read_text())
    elif (tmp / "mut_jobs.json").exists() and (tmp / "mut_res.json").exists():
        oj = json.loads((tmp / "mut_jobs.json").read_text()); orr = {r["id"]: r for r in json.loads((tmp / "mut_res.json").read_text())}
        for j in oj:
            if j["id"] in orr: cache[j["src"]] = orr[j["id"]]
    alljobs = [dict(id=f"{c['base']}#{i}", what="mutant", file="dut.v", src=lab.b64(c["src"]), jobs=lab.jobs(byid[c["base"]]),
                 expect=["fail"], stat=None) for i, c in enumerate(cands)]
    jobs = [j for j in alljobs if j["src"] not in cache]
    print(f"{len(jobs)} new mutants to grade ({len(alljobs) - len(jobs)} cached)", file=sys.stderr)
    if jobs:
        (tmp / "mut_jobs.json").write_text(json.dumps(jobs))
        subprocess.run(["node", str(REPO / "tools/lab/validate.mjs"), str(tmp / "mut_jobs.json"), str(tmp / "mut_res.json")], check=True)
        for r in json.loads((tmp / "mut_res.json").read_text()):
            j = next(x for x in jobs if x["id"] == r["id"]); cache[j["src"]] = r
        cf.write_text(json.dumps(cache))
    elif not cf.exists(): cf.write_text(json.dumps(cache))
    res = {j["id"]: cache.get(j["src"]) for j in alljobs}
    keep, per = [], {}
    for i, c in enumerate(cands):
        r = res.get(f"{c['base']}#{i}")
        if not r or r["got"] != ["fail"] or (r.get("ms") or [0])[0] > SLOW_MS: continue
        if per.get(c["base"], 0) >= PER_DESIGN: continue
        # prefer variety: at most 10 of one operator kind per design
        k = (c["base"], c["op"])
        if per.get(k, 0) >= 16: continue
        per[c["base"]] = per.get(c["base"], 0) + 1; per[k] = per.get(k, 0) + 1
        keep.append(dict(c, ms=(r.get("ms") or [0])[0]))
    (REPO / "book" / "lab_generated.json").write_text(json.dumps(keep, indent=0))
    print(f"kept {len(keep)} debug problems from {len(cands)} candidates", file=sys.stderr)

if __name__ == "__main__":
    main()
