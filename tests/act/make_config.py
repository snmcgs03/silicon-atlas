#!/usr/bin/env python3
"""make_config.py : write the RISC-V Architectural Certification Tests (ACT4) configuration for the
multi-cycle reference core (rtl/mc + rtl/fpu + rtl/vec) into a riscv-arch-test checkout.

ACT4 needs two descriptions of the hart, which must agree with each other and with the RTL:
  * a UDB architecture configuration (atlas-mc.yaml): which extensions, and every implementation-defined
    parameter (misaligned accesses trap, 16 PMP entries of 4-byte granularity, no ASID bits, ...);
  * a Sail model configuration (sail.json), so that the golden model computes the expected results for
    *this* implementation.
Both are produced here from riscv-arch-test's own sail-rv32-max-clang templates, so every choice that
differs from the template is spelled out below.

usage: make_config.py /path/to/riscv-arch-test /path/to/sail_riscv_sim
"""
import os, re, shutil, sys
import pyjson5, json

ACT, SAIL = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
TPL = os.path.join(ACT, "config/sail/sail-rv32-max-clang")
OUT = os.path.join(ACT, "config/atlas/atlas-mc")
os.makedirs(OUT, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))

CC = os.environ.get("ACT_CC", "clang-20")                   # ACT4 needs Clang 20 or later
OBJDUMP = os.environ.get("ACT_OBJDUMP", "llvm-objdump-20")
RAM_BASE, RAM_SIZE = 0x80000000, 0x400000            # tb_mc.sv with -DBIGMEM: 4 MiB at 0x8000_0000

# ------------------------------------------------------------------ extensions the core implements
EXT = ["I", "M", "A", "F", "D", "C", "B", "S", "U", "Sm",
       "Zicsr", "Zicntr", "Zifencei", "Zicond", "Zihintpause", "Zihintntl", "Zmmul",
       "Zaamo", "Zalrsc", "Zca", "Zcf", "Zcd", "Zba", "Zbb", "Zbc", "Zbs",
       "Sv32", "Svade", "Svbare",
       "Zve32x", "Zve32f", "Zvl32b", "Zvl64b", "Zvl128b"]

# ------------------------------------------------------------------ sail.json
s = pyjson5.loads(open(os.path.join(TPL, "sail.json")).read())
b = s["base"]
b["writable_hpm_counters"] = {"len": 32, "value": "0x0"}         # no mhpmcounter3-31 (read as zero)
b["mcounteren_writable_bits"] = {"len": 32, "value": "0x7"}     # CY, TM, IR
b["scounteren_writable_bits"] = {"len": 32, "value": "0x7"}
b["hcounteren_writable_bits"] = {"len": 32, "value": "0x0"}
b["mcountinhibit"] = {"supported": True, "writable_bits": {"len": 32, "value": "0x5"}}
b["writable_fiom"] = True                                        # menvcfg.FIOM, senvcfg.FIOM
b["hpmevent_width_bits"] = 32                                   # (no Sscofpmf)
b["medeleg"]["delegatable_bits"] = {"len": 64, "value": "0xB3FF"}   # not 10, 11 (ecall from M), 14
b["mideleg"]["delegatable_bits"] = {"len": "xlen", "value": "0x222"}
b["reserved_behavior"]["xtvec_mode"] = "Xtvec_Ignore"            # reserved MODE write keeps the old MODE
b["reserved_behavior"]["pmpcfg_write_only"] = "PMP_ClearPermissions"
b["privileged_isa_version"] = "Privileged_ISA_1_12"             # no medelegh / mstateen etc.
m = s["memory"]
m["asidlen"] = 0
m["pmp"].update({"grain": 0, "count": 16, "usable_count": 16, "tor_supported": True,
                 "na4_supported": True, "napot_supported": True})
m["misaligned"]["exceptions"] = {"load_store": {"Some": "AlignmentException"},
                                 "vector": {"Some": "AlignmentException"},
                                 "amo": {"Some": "AlignmentException"},
                                 "lrsc": {"Some": "AlignmentException"}}
for r in m["regions"]:                                           # resize the RAM region to the testbench's
    if int(str(r["base"]["value"]).replace("_", ""), 16) == RAM_BASE:
        r["size"] = {"len": 64, "value": hex(RAM_SIZE)}
p = s["platform"]
p["reservation"].update({"reservation_set_size_exp": 2, "require_exact_reservation_addr": True,
                         "invalidate_on_same_hart_store": False})
p["wfi_is_nop"] = True                                           # WFI retires at once, in every mode
p["wfi_available_to_user_mode"] = True
p["event_selectors"] = []
e = s["extensions"]
for k, v in e.items():                                           # everything off, then switch ours on
    if isinstance(v, dict):
        if "supported" in v: v["supported"] = False
        if "mutable_misa" in v: v["mutable_misa"] = False
for k in ("M", "A", "F", "D", "B", "S", "U", "Zicond", "Zicntr", "Zicsr", "Zifencei", "Zihintntl", "Zihintpause",
          "Zmmul", "Zaamo", "Zalrsc", "Zca", "Zcf", "Zcd", "Zba", "Zbb", "Zbs", "Zbc", "Svade", "Svbare", "Sv32"):
    e[k]["supported"] = True
e["F"]["fflags_dirty_policy"] = "Fflags_Dirty_Precise"
e["Svbare"]["sfence_vma_illegal_if_svbare_only"] = False
e["V"].update({"support_level": "Float_single", "vlen_exp": 7, "elen_exp": 5, "max_index_eew_exp": 5, "vl_use_ceil": False})
e["V"]["reserved_behavior"]["illegal_vtype"] = "IllegalVtype_SetVill"
e["V"]["vstart"]["zero_required"] = {"arith": True, "scalar_move": True}
for st in ("Stateen",):
    for k, v in e[st].items():
        if isinstance(v, dict) and "supported" in v: v["supported"] = False
s["extensions"] = e
open(os.path.join(OUT, "sail.json"), "w").write(json.dumps(s, indent=2))

# ------------------------------------------------------------------ UDB configuration
y = open(os.path.join(ACT, "config/cores/cvw/cvw-rv32gc/cvw-rv32gc.yaml")).read()
head, params = y.split("params:", 1)
versions = {}
for name, ver in re.findall(r"\{ name: (\w+), version: \"([^\"]+)\" \}", open(os.path.join(TPL, "sail-rv32-max-clang.yaml")).read()):
    versions[name] = ver
for name, ver in re.findall(r"\{ name: (\w+), version: \"([^\"]+)\" \}", head):
    versions.setdefault(name, ver)
versions.setdefault("Sm", "= 1.12.0"); versions["Sm"] = "= 1.12.0"; versions["S"] = "= 1.12.0"
ext_yaml = "\n".join(f"  - {{ name: {x}, version: \"{versions[x]}\" }}" for x in EXT)
P = dict(re.findall(r"^  (\w+): (.*)$", params, re.M))
P.update({
    "NON_STANDARD_EXTENSION_IMPLEMENTED": "false",
    "MISALIGNED_AMO": "false", "MISALIGNED_LDST": "false", "MISALIGNED_LDST_EXCEPTION_PRIORITY": "high",
    "LRSC_MISALIGNED_BEHAVIOR": '"always raise misaligned exception"',
    "LRSC_RESERVATION_STRATEGY": '"reserve exactly enough to cover the access"',
    "LRSC_FAIL_ON_NON_EXACT_LRSC": "true",
    "ASID_WIDTH": "0", "PHYS_ADDR_WIDTH": "34",
    "MARCHID_IMPLEMENTED": "false", "MIMPID_IMPLEMENTED": "false", "VENDOR_ID_BANK": "0", "VENDOR_ID_OFFSET": "0",
    "PMP_GRANULARITY": "2", "PMP_NA4_SUPPORTED": "true", "NUM_PMP_ENTRIES": "16", "NUM_USABLE_PMP_ENTRIES": "16",
    "MTVEC_BASE_ALIGNMENT_VECTORED": "4", "STVEC_BASE_ALIGNMENT_VECTORED": "4",
    "MTVEC_ILLEGAL_WRITE_BEHAVIOR": "retain",
    "MSTATUS_VS_LEGAL_VALUES": "[0, 1, 2, 3]", "HW_MSTATUS_VS_DIRTY_UPDATE": "precise",
    "WFI_U_MODE": "true", "MUTABLE_MISA_V": "false",
})
for k in list(P):                                                # parameters of extensions we do not have
    if k.startswith(("HPM_COUNTER", "IMP_ID", "ARCH_ID", "CACHE_BLOCK", "FORCE_UPGRADE_CBO", "MUTABLE_MISA_Q")):
        del P[k]
bool_list = lambda n, on: "[" + ", ".join("true" if i in on else "false" for i in range(n)) + "]"
P["HPM_COUNTER_EN"] = bool_list(32, set())
P["SCOUNTENABLE_EN"] = bool_list(32, {0, 1, 2})
lines = ["---", "$schema: config_schema.json#", "kind: architecture configuration", "type: fully configured",
         "name: atlas-mc", "description: Silicon Atlas multi-cycle reference core (RV32IMAFDC_Zba_Zbb_Zbc_Zbs_Zicond_Zve32f, M/S/U, Sv32, 16 PMP)",
         "implemented_extensions:", ext_yaml, "params:"] + [f"  {k}: {v}" for k, v in P.items()]
open(os.path.join(OUT, "atlas-mc.yaml"), "w").write("\n".join(lines) + "\n")

# ------------------------------------------------------------------ test_config, linker script, model macros
open(os.path.join(OUT, "test_config.yaml"), "w").write(
    f"name: atlas-mc\ncompiler_exe: {CC}\nobjdump_exe: {OBJDUMP}\nref_model_exe: {SAIL}\n"
    "udb_config: atlas-mc.yaml\nlinker_script: link.ld\ndut_include_dir: .\n")
ld = open(os.path.join(TPL, "link.ld")).read()
ld = re.sub(r"RAM_LENGTH = 0x[0-9A-Fa-f_]+;", f"RAM_LENGTH = {hex(RAM_SIZE)};", ld)
ld = re.sub(r"STACK_SIZE = 0x[0-9A-Fa-f_]+;", "STACK_SIZE = 0x4000;", ld)
open(os.path.join(OUT, "link.ld"), "w").write(ld)
shutil.copy(os.path.join(HERE, "rvmodel_macros.h"), os.path.join(OUT, "rvmodel_macros.h"))
print("wrote", OUT)
