# Third-party, silicon-proven IP used by the SoC (Volume 6)

| Directory | Origin | Version | License | Used for |
|---|---|---|---|---|
| `ip/pulp/riscv-dbg` | github.com/pulp-platform/riscv-dbg | commit 643607e (2026-09-15) | Solderpad Hardware License 0.51 (`LICENSE`); `tb/` remote_bitbang: SiFive / Berkeley licenses (`tb/LICENSE.*`) | RISC-V Debug Module 0.13 (`dm_top`), JTAG DTM (`dmi_jtag`), debug ROM; OpenOCD bridge for simulation |
| `ip/pulp/common_cells` | github.com/pulp-platform/common_cells | v1.24.0 (the version riscv-dbg's Bender.yml asks for) | Solderpad Hardware License 0.51 | the DMI clock-domain crossing (`cdc_2phase_clearable`, `cdc_4phase`, `cdc_reset_ctrlr`, `sync`), `fifo_v3` |
| `ip/pulp/tech_cells_generic` | github.com/pulp-platform/tech_cells_generic | master (2026) | Solderpad Hardware License 0.51 | `tc_clk_inverter`, `tc_clk_mux2` behavioural clock cells (replace with the foundry's cells in a real flow) |

The files are copied unmodified. riscv-dbg is the Debug Module of PULP, CVA6/Ariane, OpenHW CORE-V and many
taped-out chips; using it means the SoC speaks the standard debug protocol that OpenOCD and GDB expect.
