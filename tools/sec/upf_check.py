#!/usr/bin/env python3
"""Check upf/soc_top.upf against rtl/soc/soc_top.sv: every -elements path must name an instance in the RTL,
every switchable domain must have a switch and an isolation rule, and no PST state may power a hart without L2."""
import re, pathlib, sys
root = pathlib.Path(__file__).resolve().parents[2]
upf = (root / "upf/soc_top.upf").read_text(); rtl = (root / "rtl/soc/soc_top.sv").read_text()
inst = set(re.findall(r"^\s*\w+\s*(?:#\(.*?\))?\s+(\w+)\s*\(", rtl, re.M))
gen = set(re.findall(r"begin\s*:\s*(\w+)", rtl))
# instance -> module type in soc_top, and the instances inside each module of the RTL tree (for paths a.b)
itype = {m.group(2): m.group(1) for m in re.finditer(r"^\s*(\w+)\s*(?:#\(.*?\))?\s+(\w+)\s*\(", rtl, re.M)}
src = "\n".join(f.read_text() for f in (root / "rtl").rglob("*.sv"))
def inner(mod):
    m = re.search(rf"^module {mod}\b.*?^endmodule", src, re.M | re.S)
    return set(re.findall(r"^\s*\w+\s*(?:#\(.*?\))?\s+(\w+)\s*\(", m.group(0), re.M)) if m else set()
bad = []
for elems in re.findall(r"-elements \{([^}]*)\}", upf):
    for e in elems.split():
        parts = e.split(".")
        e0 = parts[-1].split("/")[0]
        if len(parts) == 2 and parts[0].split("[")[0] in gen:
            if parts[1] not in inst: bad.append(e)
        elif len(parts) == 2:
            if parts[0] not in itype or e0 not in inner(itype[parts[0]]): bad.append(e)
        elif e not in inst: bad.append(e)
doms = re.findall(r"create_power_domain (PD_\w+)\s+-elements", upf)
loops = re.search(r"foreach \{d net\} \{([^}]*)\}", upf).group(1).split()[0::2]
iso = re.search(r"foreach d \{([^}]*)\}", upf).group(1).split()
missing = [d for d in doms if d[3:] not in loops or d[3:] not in iso]
hdr = re.search(r"create_pst soc_pst -supplies\s+\{([^}]*)\}", upf).group(1).split()
illegal = []
for name, st in re.findall(r"add_pst_state (\w+)\s+-pst soc_pst -state \{([^}]*)\}", upf):
    s = dict(zip(hdr, st.split()))
    if (s["VDD_H0"] == "ON" or s["VDD_H1"] == "ON") and s["VDD_L2"] == "OFF": illegal.append(name)
n = sum(len(x.split()) for x in re.findall(r"-elements \{([^}]*)\}", upf))
ok = not bad and not missing and not illegal
print(f"UPF {'PASS' if ok else 'FAIL'}: {len(doms)} switchable domains, {n} elements resolved, "
      f"{len(re.findall('add_pst_state', upf))} PST states legal" + (f"; bad {bad} {missing} {illegal}" if not ok else ""))
sys.exit(0 if ok else 1)
