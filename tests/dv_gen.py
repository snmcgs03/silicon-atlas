#!/usr/bin/env python3
"""dv_gen.py : run riscv-dv's Python generator (pygen) for one program, in this process.

pygen's riscv_instr_base_test.run() hands the work to a multiprocessing.Pool. When the constraint
solver (pyboolector) crashes inside a pool worker, Pool.map waits forever. Calling the generator
directly makes such a crash fail at once with a non-zero exit status.

usage: PYTHONPATH=/path/to/riscv-dv/pygen python3 tests/dv_gen.py <riscv_instr_base_test options>
       (same options as pygen/pygen_src/test/riscv_instr_base_test.py, --num_of_tests=1)
"""
import sys

# Importing the test module runs the generator only when --gen_test=riscv_instr_base_test;
# rename it so the import defines the class without running it, then run one program here.
sys.argv = [a.replace("--gen_test=riscv_instr_base_test", "--gen_test=atlas_direct") for a in sys.argv]
if not any(a.startswith("--gen_test=") for a in sys.argv):
    sys.argv.append("--gen_test=atlas_direct")
from pygen_src.test import riscv_instr_base_test as t  # noqa: E402

t.riscv_base_test_ins._run_phase(0)   # an exception propagates: traceback and exit status 1
