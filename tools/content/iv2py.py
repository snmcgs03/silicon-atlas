#!/usr/bin/env python3
"""Turn book/interviews_src/*.txt into book/interviews_data13.py (T13).
Line format: track @@ level @@ question @@ answer @@ follow-up = answer ;; follow-up = answer @@ link
usage: python3 tools/content/iv2py.py
"""
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
rows = []
for f in sorted((ROOT / "book" / "interviews_src").glob("*.txt")):
    for line in f.read_text().splitlines():
        if not line.strip() or line.startswith("#"): continue
        parts = [p.strip() for p in line.split("@@")]
        assert len(parts) == 6, (f.name, line[:80])
        track, lvl, q, a, fu, link = parts
        fs = []
        for x in fu.split(";;"):
            fq, _, fa = x.partition(" = ")
            assert fa, (f.name, x)
            fs.append((fq.strip(), fa.strip()))
        rows.append((track, int(lvl), q, a, fs, link))
out = ['"""Interview questions, part 13: design for test, physical implementation, analog and mixed-signal, formal and protocol compliance.', "Generated from book/interviews_src/*.txt by tools/content/iv2py.py.", '"""', "from interviews_data5 import t", "", "T13 = ["]
for r in rows: out.append(f"t({r[0]!r}, {r[1]}, {r[2]!r},\n  {r[3]!r},\n  {r[4]!r}, {r[5]!r}),")
out.append("]")
(ROOT / "book" / "interviews_data13.py").write_text("\n".join(out) + "\n")
print(f"{len(rows)} questions")
