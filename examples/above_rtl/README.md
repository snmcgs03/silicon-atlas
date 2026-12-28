# Above RTL: the Volume 25 examples

Every file here is used in Volume 25 of Silicon Atlas (HLS and hardware generators) and was run as shown.

| File | What it is | Run |
|---|---|---|
| `crc32.x` | CRC-32 byte update in DSLX, with the 0xCBF43926 check-value test | `bash run_xls.sh crc32.x crc32_byte` |
| `fir4.x` | 4-tap FIR filter in DSLX | `bash run_xls.sh fir4.x fir4` |
| `accum.x` | a running-sum proc with ready/valid channels and a `#[test_proc]` | `bash run_xls.sh accum.x Accum --generator=pipeline --pipeline_stages=1 --delay_model=unit --reset=rst` |
| `lang.x` | language tour: struct, enum and match, a parametric function, a quickcheck | `bash run_xls.sh lang.x alu` |
| `crc32_byte.v`, `accum.v`, `alu.v` | the Verilog XLS v0.0.0-11580-ga4435354f generated from the files above | |
| `test_crc32.py` | cocotb: `crc32_byte.v` against Python's `zlib.crc32` | `python3 test_crc32.py` |
| `test_accum.py` | cocotb: `accum.v` as a stream with random back-pressure | `python3 test_accum.py` |
| `Makefile` | the same tests with cocotb's Makefile flow | `make` |
| `counter_amaranth.py` | an 8-bit counter in Amaranth, written out as `counter_amaranth.v` | `python3 counter_amaranth.py` |
| `Counter.scala`, `CounterSpinal.scala` | the same counter in Chisel and SpinalHDL (need Scala and sbt; not run by the book's checks) | |
| `run_xls.sh` | test, lower, optimise and generate Verilog for one DSLX file | see the header of the script |

## Set up

- XLS: Linux x64 or WSL on Windows. Download a release from https://github.com/google/xls/releases, unpack it and set `XLS` to that folder, for example `export XLS=$HOME/xls`. Volume 25, chapter "Your laptop lab", has every command.
- cocotb and Icarus Verilog: `pip install cocotb` and Icarus from OSS CAD Suite or `sudo apt install iverilog`.
- Amaranth: `pip install amaranth amaranth-yosys`.

The DSLX-to-RTL problems of the Proving Ground are in `tools/xls/dslx_problems/`; `bash tools/xls/prove_dslx_refs.sh` proves every reference answer equal to the XLS output.
