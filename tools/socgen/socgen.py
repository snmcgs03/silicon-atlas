#!/usr/bin/env python3
"""socgen.py : the Silicon Atlas SoC generator (Volume 6, chapter "An SoC generator").

  python3 tools/socgen/socgen.py configs/socgen/atlas.yaml            -> build/socgen/atlas/...
  python3 tools/socgen/socgen.py configs/socgen/atlas.yaml --out DIR
  python3 tools/socgen/socgen.py --check configs/socgen/bad_*.yaml     (validation only; exit 1 on any error)

One YAML file describes the SoC; every view is generated from it, so they cannot disagree:
  rtl/soc_top.sv        the top level: harts, caches, L2, device fabric, devices, interrupts, debug
                        (template: tools/socgen/soc_top_template.svt; --install writes atlas into rtl/soc/soc_top.sv)
  soc.f                 Verilator/simulator file list (rtl/soc/soc.f with this soc_top)
  sw/soc_map.h          C: bases, interrupt numbers, HAS_* flags, harts, RAM (soc.h and the boot ROM include it)
  sw/link.ld            linker script: RAM base and size, one 4 KiB stack per hart
  sw/<name>.dts/.dtb    device tree (OpenSBI / an OS)
  ipxact/<name>.xml     IEEE 1685-2014 (IP-XACT) memory map of the device region
  doc/datasheet.md      memory map, interrupt map, configuration, pins
  build.env             the values the simulation scripts need (harts, cache sets, boot mode)
Fixed by the platform (not configurable here, with the reason):
  Debug Module 0x0000_0000 (riscv-dbg's halt loop at 0x800), boot ROM 0x0000_1000 (reset vector of every hart),
  test device 0x0010_0000, CLINT 0x0200_0000, PLIC 0x0C00_0000 (QEMU virt / SiFive layout: OpenSBI's generic
  platform finds them through the device tree, the boot ROM uses them before any table exists), RAM base
  0x8000_0000 (the core's reset path and the simulation DRAM model)."""
import sys, re, json, pathlib, subprocess, argparse
try:
    import yaml
except ImportError:
    sys.exit("socgen: needs PyYAML (pip install pyyaml)")

ROOT = pathlib.Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------- device catalogue
# slot: APB select line (fixed, so the testbench's protocol checker and the decode width do not change);
# size: region size (power of two); irqs: interrupt outputs in order; required: must be present.
PLATFORM = {   # name: (slot, base, size)
    "rom":   (0,  0x0000_1000, 0x1000),
    "test":  (1,  0x0010_0000, 0x1000),
    "clint": (2,  0x0200_0000, 0x1_0000),
    "plic":  (3,  0x0C00_0000, 0x400_0000),
    "debug": (10, 0x0000_0000, 0x1000),
}
CATALOG = {
    "uart":   dict(slot=4,  size=0x1000, irqs=["uart"], required=True, compat="ns16550a",
                   doc="16550 UART, byte registers"),
    "gpio":   dict(slot=5,  size=0x1000, irqs=["gpio"], compat="atlas,gpio", doc="32 GPIO, edge interrupts"),
    "dma":    dict(slot=6,  size=0x1000, irqs=["dma"], compat="atlas,dma", doc="coherent DMA engine"),
    "spi":    dict(slot=8,  size=0x1000, irqs=["spi"], compat="atlas,spi-xip",
                   doc="SPI NOR controller; XIP window (slot 7, 256 MiB, 16 MiB aliased)"),
    "wdt":    dict(slot=9,  size=0x1000, irqs=["wdt"], compat="atlas,wdt", doc="watchdog, two-stage"),
    "periph": dict(slot=11, size=0x1000, irqs=["timer", "i2c", "rtc"], compat=None,
                   doc="timer/PWM +0x000, I2C +0x100, RTC +0x200 (own clock, power domain), pin mux +0x300"),
}
XIP_SLOT, XIP_SIZE = 7, 0x1000_0000
NS = 12

class ConfigError(Exception):
    pass

def num(v, what):
    if isinstance(v, int) and not isinstance(v, bool):
        return v
    if isinstance(v, str):
        try:
            return int(v.replace("_", ""), 0)
        except ValueError:
            pass
    raise ConfigError(f"{what}: '{v}' is not an integer")

def pow2(v):
    return v > 0 and v & (v - 1) == 0

# ---------------------------------------------------------------- load and validate
def load(path):
    raw = yaml.safe_load(pathlib.Path(path).read_text())
    if not isinstance(raw, dict):
        raise ConfigError("top level must be a mapping")
    errs = []
    def need(cond, msg):
        if not cond:
            errs.append(msg)
    known = {"name", "description", "harts", "l1_sets", "l2_sets", "l2_latency", "sb_depth", "clock_hz", "ram", "devices"}
    for k in raw:
        need(k in known, f"unknown key '{k}' (known: {', '.join(sorted(known))})")
    c = {}
    c["name"] = str(raw.get("name", ""))
    need(re.fullmatch(r"[a-z][a-z0-9_]{0,30}", c["name"]) is not None, "name: lower case letters, digits, _ (1-31 characters)")
    c["description"] = str(raw.get("description", ""))
    try:
        c["harts"] = num(raw.get("harts", 2), "harts")
        c["l1_sets"] = num(raw.get("l1_sets", 64), "l1_sets")
        c["l2_sets"] = num(raw.get("l2_sets", 256), "l2_sets")
        c["l2_latency"] = num(raw.get("l2_latency", 3), "l2_latency")
        c["sb_depth"] = num(raw.get("sb_depth", 4), "sb_depth")
        c["clock_hz"] = num(raw.get("clock_hz", 50_000_000), "clock_hz")
        ram = raw.get("ram", {}) or {}
        c["ram_base"] = num(ram.get("base", 0x8000_0000), "ram.base")
        c["ram_size"] = num(ram.get("size", 0x10_0000), "ram.size")
    except ConfigError as e:
        raise ConfigError(str(e))
    need(1 <= c["harts"] <= 8, "harts: 1..8 (the boot ROM wakes harts 1..7; PLIC contexts 2 per hart)")
    need(pow2(c["l1_sets"]) and 4 <= c["l1_sets"] <= 1024, "l1_sets: power of two, 4..1024 (16-byte lines)")
    need(pow2(c["l2_sets"]) and 16 <= c["l2_sets"] <= 4096, "l2_sets: power of two, 16..4096")
    need(c["l2_sets"] >= c["l1_sets"], "l2_sets >= l1_sets (the L2 is inclusive)")
    need(1 <= c["l2_latency"] <= 8, "l2_latency: 1..8 clocks")
    need(pow2(c["sb_depth"]) and 1 <= c["sb_depth"] <= 16, "sb_depth: power of two, 1..16")
    need(1_000_000 <= c["clock_hz"] <= 2_000_000_000, "clock_hz: 1 MHz..2 GHz")
    need(c["ram_base"] == 0x8000_0000, "ram.base: fixed at 0x8000_0000 (reset path of the boot ROM and the DRAM model)")
    need(pow2(c["ram_size"]) and 0x1_0000 <= c["ram_size"] <= 0x4000_0000, "ram.size: power of two, 64 KiB..1 GiB")
    need(c["ram_size"] >= 0x1_0000 + 0x1000 * c["harts"], "ram.size: too small for the program and one 4 KiB stack per hart")

    devs = raw.get("devices", {}) or {}
    need(isinstance(devs, dict), "devices: a mapping name -> {base, irq}")
    c["dev"] = {}
    for name, d in (devs.items() if isinstance(devs, dict) else []):
        if name not in CATALOG:
            errs.append(f"devices.{name}: unknown device (catalogue: {', '.join(CATALOG)})")
            continue
        d = d or {}
        cat = CATALOG[name]
        for k in d:
            need(k in ("base", "irq", "xip"), f"devices.{name}.{k}: unknown key (base, irq, xip)")
        try:
            base = num(d.get("base"), f"devices.{name}.base")
            irq = d.get("irq")
            irqs = [num(x, f"devices.{name}.irq") for x in (irq if isinstance(irq, list) else [irq])]
            xip = num(d.get("xip", 0x2000_0000), f"devices.{name}.xip") if name == "spi" else None
        except ConfigError as e:
            errs.append(str(e)); continue
        need(len(irqs) == len(cat["irqs"]), f"devices.{name}.irq: {len(cat['irqs'])} number(s) ({', '.join(cat['irqs'])})")
        c["dev"][name] = dict(base=base, size=cat["size"], irqs=irqs, xip=xip)
    for name, cat in CATALOG.items():
        need(not cat.get("required") or name in c["dev"], f"devices.{name}: required (the console and the runtime's output)")

    # memory map: alignment, overlap, region
    regions = [(n, b, s) for n, (_, b, s) in PLATFORM.items()]
    for n, d in c["dev"].items():
        regions.append((n, d["base"], d["size"]))
        if d["xip"] is not None:
            regions.append((n + ".xip", d["xip"], XIP_SIZE))
    for n, b, s in regions:
        need(b % s == 0, f"{n}: base 0x{b:08X} not aligned to its size 0x{s:X} (the decode is one mask compare)")
        need(b + s <= c["ram_base"], f"{n}: 0x{b:08X}-0x{b + s - 1:08X} reaches the RAM region at 0x{c['ram_base']:08X}")
    rs = sorted(regions, key=lambda r: r[1])
    for (n1, b1, s1), (n2, b2, s2) in zip(rs, rs[1:]):
        need(b1 + s1 <= b2, f"{n1} (0x{b1:08X}-0x{b1 + s1 - 1:08X}) overlaps {n2} (0x{b2:08X}-0x{b2 + s2 - 1:08X})")
    # interrupts: 1..31, unique
    seen = {}
    for n, d in c["dev"].items():
        for src, nm in zip(d["irqs"], CATALOG[n]["irqs"]):
            need(1 <= src <= 31, f"devices.{n}.irq {src}: PLIC sources are 1..31 (0 means 'no interrupt')")
            need(src not in seen, f"interrupt {src}: used by {seen.get(src)} and {nm}")
            seen[src] = nm
    if errs:
        raise ConfigError("\n".join(errs))
    c["irq"] = {nm: src for n, d in c["dev"].items() for src, nm in zip(d["irqs"], CATALOG[n]["irqs"])}
    c["boot"] = "flash" if "spi" in c["dev"] else "dram"
    return c

# ---------------------------------------------------------------- RTL
def h32(v):
    return f"32'h{v >> 16:04X}_{v & 0xFFFF:04X}"

def rtl_top(c, src):
    has = lambda n: n in c["dev"]
    D = c["dev"]
    # decode table: slot -> (base, mask)
    slots = {}
    for n, (sl, b, s) in PLATFORM.items():
        slots[sl] = (n, b, s - 1)
    for n, d in D.items():
        slots[CATALOG[n]["slot"]] = (n, d["base"], d["size"] - 1)
        if n == "spi":
            slots[XIP_SLOT] = ("spi.xip", d["xip"], XIP_SIZE - 1)
    sen = sum(1 << k for k in slots)
    sbase = "{" + ", ".join(h32(slots[k][1]) if k in slots else "32'h0" for k in reversed(range(NS))) + "}"
    smask = "{" + ", ".join(h32(slots[k][2]) if k in slots else "32'h0" for k in reversed(range(NS))) + "}"
    mapc = "\n".join(f"//   slot {k:2}  0x{slots[k][1]:08X} - 0x{slots[k][1] + slots[k][2]:08X}  {slots[k][0]}" for k in sorted(slots, key=lambda k: slots[k][1]))
    irqc = ", ".join(f"{src} {nm}" for nm, src in sorted(c["irq"].items(), key=lambda x: x[1]))
    plic = " ".join(f"plic_src[{src}] = irq_{nm};" for nm, src in sorted(c["irq"].items(), key=lambda x: x[1]))

    # the hand-written top is the template for the parts the generator does not change (harts, caches, L2,
    # coherence, debug): copied verbatim, so a generated reference SoC is the hand-written one
    t = src
    i0 = t.index("  // ---------------- resets ----------------")
    i1 = t.index("  // ---------------- device fabric ----------------")
    i2 = t.index("  // ---------------- debug: PULP riscv-dbg")
    core, debug = t[i0:i1], t[i2:]
    ports = t[t.index("  input  logic          clk, rst_n,"):i0]
    out = [f"""// soc_top.sv : GENERATED by tools/socgen/socgen.py from {c['src']} - do not edit; edit the YAML.
// {c['name']}: {c['description']}
// {c['harts']} hart(s), L1 {c['l1_sets']} sets x 16 B, L2 {c['l2_sets']} sets x 16 B, store buffer {c['sb_depth']}, RAM {c['ram_size'] // 1024} KiB at 0x{c['ram_base']:08X}, boot from {c['boot']}
// Memory map (APB slots):
{mapc}
// PLIC sources: {irqc}
// Pin-compatible with the reference SoC: ports of absent devices are tied to their idle levels.
module soc_top #(parameter int N = {c['harts']}, parameter int L1_SETS = {c['l1_sets']}, parameter int L2_SETS = {c['l2_sets']}, parameter int L2_LAT = {c['l2_latency']},
                 parameter int SB_DEPTH = {c['sb_depth']}, parameter string ROM_INIT = "",
                 parameter logic [31:0] RAM_BASE = {h32(c['ram_base'])}, parameter logic [31:0] RAM_SIZE = {h32(c['ram_size'])},
                 parameter logic [23:0] XIP_OFFSET = 24'h0) (
""", ports, core]
    out.append(f"""  // ---------------- device fabric (generated) ----------------
  localparam int NS = {NS};
  localparam logic [NS-1:0]    SEN   = {NS}'b{sen:0{NS}b};
  localparam logic [NS*32-1:0] SBASE = {sbase};
  localparam logic [NS*32-1:0] SMASK = {smask};
  logic [NS-1:0] psel, pready, pslverr;
  logic          penable, pwrite;
  logic [31:0]   paddr, pwdata, prdata [NS];
  logic [3:0]    pstrb;
  soc_apb #(.NS(NS), .M(3), .GEN(1'b1), .SEN(SEN), .SBASE(SBASE), .SMASK(SMASK)) apb (
    .clk, .rst_n(sys_rst_n), .aw_valid(io_awv), .w_valid(io_wv), .b_ready(io_br), .ar_valid(io_arv), .r_ready(io_rr),
    .aw_ready(io_awr), .w_ready(io_wr), .b_valid(io_bv), .ar_ready(io_arr), .r_valid(io_rv),
    .aw_addr(io_awa), .w_data(io_wd), .ar_addr(io_ara), .w_strb(io_ws), .b_resp(io_bresp), .r_resp(io_rresp), .r_data(io_rd),
    .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr);
  // slots the decode never selects (absent devices): answer "error" if they ever were
""")
    unused = [k for k in range(NS) if k not in slots]
    for k in unused:
        out.append(f"  assign prdata[{k}] = '0; assign pready[{k}] = 1'b1; assign pslverr[{k}] = 1'b1;\n")
    out.append(f"""
  logic irq_uart, irq_gpio, irq_dma, irq_wdt, irq_spi, irq_timer, irq_i2c, irq_rtc, pm_uart_rx;
  logic [31:0] plic_src;
  soc_rom #(.INIT(ROM_INIT)) rom (.clk, .psel(psel[0]), .penable, .pwrite, .paddr, .prdata(prdata[0]), .pslverr(pslverr[0]));
  assign pready[0] = 1'b1;
  soc_testdev tdev (.psel(psel[1]), .penable, .pwrite, .pwdata, .exit_valid, .exit_data);
  assign prdata[1] = '0; assign pslverr[1] = 1'b0; assign pready[1] = 1'b1;
  soc_clint #(.N(N)) clint (.clk, .rst_n(sys_rst_n), .psel(psel[2]), .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata(prdata[2]),
                            .msip, .mtip, .mtime);
  assign pslverr[2] = 1'b0; assign pready[2] = 1'b1;
  always_comb begin
    plic_src = '0; {plic}
  end
  soc_plic #(.N(N)) plic (.clk, .rst_n(sys_rst_n), .psel(psel[3]), .penable, .pwrite, .paddr, .pwdata, .prdata(prdata[3]),
                          .src(plic_src), .meip, .seip);
  assign pslverr[3] = 1'b0; assign pready[3] = 1'b1;
  soc_uart uart (.clk, .rst_n(sys_rst_n), .psel(psel[4]), .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata(prdata[4]),
                 .pready(pready[4]), .pslverr(pslverr[4]), .irq(irq_uart), .tx(uart_tx), .rx(uart_rx & pm_uart_rx));
""")
    if has("gpio"):
        out.append("""  soc_gpio gpio (.clk, .rst_n(sys_rst_n), .psel(psel[5]), .penable, .pwrite, .paddr, .pwdata, .prdata(prdata[5]), .irq(irq_gpio),
                 .gpio_in, .gpio_out, .gpio_oe);
  assign pslverr[5] = 1'b0; assign pready[5] = 1'b1;
""")
    else:
        out.append("  // no GPIO: outputs idle\n  assign gpio_out = '0; assign gpio_oe = '0; assign irq_gpio = 1'b0;\n")
    if has("dma"):
        out.append("""  soc_dma #(.RAM_BASE(RAM_BASE), .RAM_SIZE(RAM_SIZE)) dma (
    .clk, .rst_n(sys_rst_n), .psel(psel[6]), .penable, .pwrite, .paddr, .pwdata, .prdata(prdata[6]), .irq(irq_dma),
    .d_req(x_req[0]), .d_we(x_we[0]), .d_addr(x_addr[0]), .d_wdata(x_wdata[0]), .d_wstrb(x_wstrb[0]),
    .d_ack(x_ack[0]), .d_err(x_err), .d_rdata(x_rdata),
    .aw_valid(io_awv[1]), .w_valid(io_wv[1]), .b_ready(io_br[1]), .ar_valid(io_arv[1]), .r_ready(io_rr[1]),
    .aw_ready(io_awr[1]), .w_ready(io_wr[1]), .b_valid(io_bv[1]), .ar_ready(io_arr[1]), .r_valid(io_rv[1]),
    .aw_addr(io_awa[1]), .ar_addr(io_ara[1]), .w_data(io_wd[1]), .w_strb(io_ws[1]),
    .b_resp(io_bresp[1]), .r_resp(io_rresp[1]), .r_data(io_rd[1]));
  assign pslverr[6] = 1'b0; assign pready[6] = 1'b1;
""")
    else:
        out.append("""  // no DMA engine: its coherent port and its device-fabric port stay idle
  assign x_req[0] = 1'b0; assign x_we[0] = 1'b0; assign x_addr[0] = '0; assign x_wdata[0] = '0; assign x_wstrb[0] = '0;
  assign io_awv[1] = 1'b0; assign io_wv[1] = 1'b0; assign io_arv[1] = 1'b0; assign io_br[1] = 1'b1; assign io_rr[1] = 1'b1;
  assign io_awa[1] = '0; assign io_ara[1] = '0; assign io_wd[1] = '0; assign io_ws[1] = '0; assign irq_dma = 1'b0;
""")
    if has("spi"):
        out.append("""  // SPI NOR controller: slot 7 = the XIP window, slot 8 = its registers
  soc_spi #(.XIP_BASE(""" + h32(D["spi"]["xip"]) + """), .XIP_OFFSET(XIP_OFFSET)) spi (.clk, .rst_n(sys_rst_n), .r_psel(psel[8]), .penable, .pwrite, .paddr, .pwdata,
               .r_prdata(prdata[8]), .r_pready(pready[8]), .r_pslverr(pslverr[8]),
               .x_psel(psel[7]), .x_prdata(prdata[7]), .x_pready(pready[7]), .x_pslverr(pslverr[7]),
               .irq(irq_spi), .sck(spi_sck), .cs_n(spi_cs_n), .mosi(spi_mosi), .mosi_oe(spi_mosi_oe), .dq_i(spi_dq));
""")
    else:
        out.append("  // no SPI flash: pins idle (CS# high)\n  assign spi_sck = 1'b0; assign spi_cs_n = 1'b1; assign spi_mosi = 1'b0; assign spi_mosi_oe = 1'b0; assign irq_spi = 1'b0;\n")
    if has("wdt"):
        out.append("""  soc_wdt wdt (.clk, .rst_n(sys_rst_n), .psel(psel[9]), .penable, .pwrite, .paddr, .pwdata, .prdata(prdata[9]),
               .pready(pready[9]), .pslverr(pslverr[9]), .irq(irq_wdt), .wdt_reset);
""")
    else:
        out.append("  // no watchdog\n  assign wdt_reset = 1'b0; assign irq_wdt = 1'b0;\n")
    if has("periph"):
        out.append("""  // peripheral subsystem: pad functions GPIO = SoC GPIO[7:0], UART = second copy of the UART pins,
  // I2C and PWM from the subsystem; the RTC domain reset is synchronised to clk_rtc and held while off
  logic rtc_rst_n, ps_spi_miso_unused;
  logic [7:0] ps_gpio_i_unused;
  cr_rst_sync rtc_rs (.clk(clk_rtc), .arst_n(sys_rst_n && rtc_pwr_on), .rst_n(rtc_rst_n));
  ps_top periph (.clk, .rst_n(sys_rst_n), .clk_rtc, .rtc_rst_n, .rtc_pwr_on, .rtc_iso,
                 .psel(psel[11]), .penable, .pwrite, .paddr(paddr[11:0]), .pwdata, .pstrb,
                 .prdata(prdata[11]), .pready(pready[11]), .pslverr(pslverr[11]),
                 .pad_i, .pad_o, .pad_oe, .pad_pu, .gpio_o(gpio_out[7:0]), .gpio_oe(gpio_oe[7:0]), .gpio_i(ps_gpio_i_unused),
                 .uart_tx, .uart_rx(pm_uart_rx), .spi_sck(1'b0), .spi_mosi(1'b0), .spi_cs_n(1'b1), .spi_miso(ps_spi_miso_unused),
                 .irq_timer, .irq_i2c, .irq_rtc);
""")
    else:
        out.append("  // no peripheral subsystem: pads released, second UART input idle\n  assign pad_o = '0; assign pad_oe = '0; assign pad_pu = '0; assign pm_uart_rx = 1'b1;\n  assign irq_timer = 1'b0; assign irq_i2c = 1'b0; assign irq_rtc = 1'b0;\n")
    out.append("\n" + debug)
    return "".join(out)

# ---------------------------------------------------------------- software views
def soc_map_h(c):
    D = c["dev"]
    L = [f"// soc_map.h : GENERATED by tools/socgen/socgen.py from {c['src']} - do not edit.",
         f"// {c['name']}: {c['description']}",
         "#pragma once" if False else "#ifndef SOC_MAP_H", "#define SOC_MAP_H",
         f"#define SOC_NAME \"{c['name']}\"", f"#define NHARTS_MAX {c['harts']}",
         f"#define CLOCK_HZ {c['clock_hz']}u", f"#define RAM_BASE 0x{c['ram_base']:08X}", f"#define RAM_SIZE 0x{c['ram_size']:08X}",
         f"#define L1_SETS {c['l1_sets']}", f"#define L2_SETS {c['l2_sets']}",
         "#define CLINT_BASE 0x02000000u", "#define PLIC_BASE 0x0C000000u"]
    for n in CATALOG:
        L.append(f"#define HAS_{n.upper()} {1 if n in D else 0}")
    for n, d in D.items():
        L.append(f"#define {n.upper()}_BASE 0x{d['base']:08X}u")
        if n == "spi":
            L.append(f"#define FLASH_BASE 0x{d['xip']:08X}u")
    for nm, src in sorted(c["irq"].items(), key=lambda x: x[1]):
        L.append(f"#define IRQ_{nm.upper()} {src}")
    L.append("#endif")
    return "\n".join(L) + "\n"

def link_ld(c):
    top = c["ram_base"] + c["ram_size"]
    return f"""/* link.ld : GENERATED by tools/socgen/socgen.py from {c['src']}. All harts start at RAM_BASE. */
OUTPUT_ARCH(riscv)
ENTRY(_start)
MEMORY {{ RAM (rwx) : ORIGIN = 0x{c['ram_base']:08X}, LENGTH = 0x{c['ram_size']:X} }}
SECTIONS {{
  .text   : {{ *(.text.init) *(.text .text.*) }} > RAM
  .rodata : {{ *(.rodata .rodata.*) *(.srodata .srodata.*) }} > RAM
  . = ALIGN(16);
  .data   : {{ *(.data .data.*) *(.sdata .sdata.*) }} > RAM
  . = ALIGN(16);
  __bss_start = .;
  .bss    : {{ *(.bss .bss.*) *(.sbss .sbss.*) *(COMMON) }} > RAM
  . = ALIGN(16);
  __bss_end = .;
  _stack_top = 0x{top:08X};                      /* 4 KiB per hart below the top of RAM (crt0: sp = top - 4 KiB x hartid) */
  ASSERT(__bss_end <= _stack_top - {c['harts']} * 0x1000, "program overlaps the hart stacks")
}}
"""

def dts(c):
    D, n = c["dev"], c["harts"]
    clk = c["clock_hz"]
    cpus = "".join(f"""
    cpu{h}: cpu@{h} {{
      device_type = "cpu"; reg = <{h}>; status = "okay"; compatible = "riscv";
      riscv,isa = "rv32imafdc_zicsr_zifencei"; riscv,isa-base = "rv32i";
      riscv,isa-extensions = "i", "m", "a", "f", "d", "c", "zicsr", "zifencei", "zicntr";
      mmu-type = "riscv,sv32"; clock-frequency = <{clk}>;
      cpu{h}_intc: interrupt-controller {{ #interrupt-cells = <1>; interrupt-controller; compatible = "riscv,cpu-intc"; }};
    }};""" for h in range(n))
    clint_ints = " ".join(f"&cpu{h}_intc 3 &cpu{h}_intc 7" for h in range(n))
    plic_ints = " ".join(f"&cpu{h}_intc 11 &cpu{h}_intc 9" for h in range(n))
    irq = c["irq"]
    nodes = []
    u = D["uart"]["base"]
    nodes.append(f"""    serial@{u:x} {{ compatible = "ns16550a"; reg = <0x{u:x} 0x100>; reg-shift = <0>; reg-io-width = <1>;
                      clock-frequency = <1843200>; current-speed = <115200>; interrupt-parent = <&plic>; interrupts = <{irq['uart']}>; }};""")
    for nm in ("gpio", "dma", "wdt"):
        if nm in D:
            b = D[nm]["base"]; tag = {"wdt": "watchdog"}.get(nm, nm)
            nodes.append(f"""    {tag}@{b:x} {{ compatible = "{CATALOG[nm]['compat']}"; reg = <0x{b:x} 0x1000>; interrupt-parent = <&plic>; interrupts = <{irq[nm]}>; }};""")
    if "spi" in D:
        b, x = D["spi"]["base"], D["spi"]["xip"]
        nodes.append(f"""    spi@{b:x} {{ compatible = "atlas,spi-xip"; reg = <0x{b:x} 0x1000>, <0x{x:x} 0x1000000>; interrupt-parent = <&plic>; interrupts = <{irq['spi']}>; }};""")
    if "periph" in D:
        b = D["periph"]["base"]
        nodes.append(f"""    timer@{b:x} {{ compatible = "atlas,pwm-timer"; reg = <0x{b:x} 0x100>; #pwm-cells = <2>; interrupt-parent = <&plic>; interrupts = <{irq['timer']}>; }};
    i2c@{b + 0x100:x} {{ compatible = "atlas,i2c"; reg = <0x{b + 0x100:x} 0x100>; #address-cells = <1>; #size-cells = <0>;
                   clock-frequency = <100000>; interrupt-parent = <&plic>; interrupts = <{irq['i2c']}>;
                   eeprom@50 {{ compatible = "atmel,24c02"; reg = <0x50>; }}; }};
    rtc@{b + 0x200:x} {{ compatible = "atlas,rtc"; reg = <0x{b + 0x200:x} 0x100>; interrupt-parent = <&plic>; interrupts = <{irq['rtc']}>; }};
    pinctrl@{b + 0x300:x} {{ compatible = "atlas,pinmux"; reg = <0x{b + 0x300:x} 0x100>; }};""")
    ndev = max(irq.values())
    return f"""/* GENERATED by tools/socgen/socgen.py from {c['src']} */
/dts-v1/;
/ {{
  #address-cells = <1>; #size-cells = <1>;
  compatible = "atlas,{c['name']}", "atlas,riscv-soc"; model = "Silicon Atlas {c['name']} ({n} hart{'s' if n > 1 else ''})";
  chosen {{ stdout-path = "/soc/serial@{u:x}:115200"; }};
  cpus {{
    #address-cells = <1>; #size-cells = <0>;
    timebase-frequency = <{clk}>;{cpus}
  }};
  poweroff {{ compatible = "syscon-poweroff"; regmap = <&test>; offset = <0>; value = <0x5555>; }};
  reboot {{ compatible = "syscon-reboot"; regmap = <&test>; offset = <0>; value = <0x7777>; }};
  memory@{c['ram_base']:x} {{ device_type = "memory"; reg = <0x{c['ram_base']:x} 0x{c['ram_size']:x}>; }};
  soc {{
    #address-cells = <1>; #size-cells = <1>; compatible = "simple-bus"; ranges;
    test: test@100000 {{ compatible = "sifive,test1", "sifive,test0", "syscon"; reg = <0x100000 0x1000>; }};
    clint@2000000 {{ compatible = "sifive,clint0", "riscv,clint0"; reg = <0x2000000 0x10000>; interrupts-extended = <{clint_ints}>; }};
    plic: interrupt-controller@c000000 {{
      compatible = "sifive,plic-1.0.0", "riscv,plic0"; reg = <0xc000000 0x4000000>;
      #interrupt-cells = <1>; #address-cells = <0>; interrupt-controller;
      interrupts-extended = <{plic_ints}>; riscv,ndev = <{ndev}>;
    }};
{chr(10).join(nodes)}
  }};
}};
"""

def ipxact(c):
    blocks = []
    for n, d in sorted(c["dev"].items(), key=lambda x: x[1]["base"]):
        blocks.append((n, d["base"], d["size"]))
        if n == "spi":
            blocks.append(("spi_xip", d["xip"], XIP_SIZE))
    for n, (_, b, s) in PLATFORM.items():
        blocks.append((n, b, s))
    blocks.sort(key=lambda x: x[1])
    ab = "".join(f"""
        <ipxact:addressBlock>
          <ipxact:name>{n}</ipxact:name>
          <ipxact:baseAddress>'h{b:08X}</ipxact:baseAddress>
          <ipxact:range>'h{s:X}</ipxact:range>
          <ipxact:width>32</ipxact:width>
          <ipxact:usage>{'memory' if n in ('rom', 'spi_xip') else 'register'}</ipxact:usage>
          <ipxact:access>{'read-only' if n in ('rom', 'spi_xip') else 'read-write'}</ipxact:access>
        </ipxact:addressBlock>""" for n, b, s in blocks)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- GENERATED by tools/socgen/socgen.py from {c['src']} -->
<ipxact:component xmlns:ipxact="http://www.accellera.org/XMLSchema/IPXACT/1685-2014"
                  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                  xsi:schemaLocation="http://www.accellera.org/XMLSchema/IPXACT/1685-2014 http://www.accellera.org/XMLSchema/IPXACT/1685-2014/index.xsd">
  <ipxact:vendor>silicon-atlas.org</ipxact:vendor>
  <ipxact:library>soc</ipxact:library>
  <ipxact:name>{c['name']}</ipxact:name>
  <ipxact:version>1.0</ipxact:version>
  <ipxact:memoryMaps>
    <ipxact:memoryMap>
      <ipxact:name>device_region</ipxact:name>{ab}
      <ipxact:addressUnitBits>8</ipxact:addressUnitBits>
    </ipxact:memoryMap>
  </ipxact:memoryMaps>
</ipxact:component>
"""

def datasheet(c):
    D = c["dev"]
    rows = []
    for n, (sl, b, s) in PLATFORM.items():
        rows.append((b, s, n, sl, "-", {"rom": "boot ROM (reset vector of every hart)", "test": "test/exit device",
                     "clint": "CLINT: msip, mtimecmp, mtime", "plic": "PLIC: 31 sources, 2 contexts per hart",
                     "debug": "Debug Module memory (riscv-dbg)"}[n]))
    for n, d in D.items():
        rows.append((d["base"], d["size"], n, CATALOG[n]["slot"], ", ".join(map(str, d["irqs"])), CATALOG[n]["doc"]))
        if n == "spi":
            rows.append((d["xip"], XIP_SIZE, "spi.xip", XIP_SLOT, "-", "flash execute-in-place window (read only)"))
    rows.append((c["ram_base"], c["ram_size"], "ram", "-", "-", "DRAM over AXI4, cacheable, coherent"))
    rows.sort()
    mm = "\n".join(f"| 0x{b:08X} | 0x{b + s - 1:08X} | {n} | {sl} | {irq} | {doc} |" for b, s, n, sl, irq, doc in rows)
    ir = "\n".join(f"| {src} | {nm} |" for nm, src in sorted(c["irq"].items(), key=lambda x: x[1]))
    absent = [n for n in CATALOG if n not in D]
    pins = {"spi": "spi_sck, spi_cs_n, spi_mosi, spi_mosi_oe, spi_dq[3:0]", "gpio": "gpio_in[31:0], gpio_out[31:0], gpio_oe[31:0]",
            "wdt": "wdt_reset", "periph": "pad_i/o/oe/pu[7:0], clk_rtc, rtc_pwr_on, rtc_iso", "dma": "-", "uart": "uart_tx, uart_rx"}
    return f"""# {c['name']} - datasheet (GENERATED by tools/socgen/socgen.py from {c['src']})

{c['description']}

## Configuration
| Parameter | Value |
|---|---|
| Harts | {c['harts']} x RV32IMAFDC (mc_core), machine/supervisor/user, Sv32 |
| L1 data cache per hart | {c['l1_sets']} sets x 16 B = {c['l1_sets'] * 16 // 1024 if c['l1_sets'] >= 64 else c['l1_sets'] * 16} {'KiB' if c['l1_sets'] >= 64 else 'B'}, MESI |
| Shared L2 | {c['l2_sets']} sets x 16 B = {c['l2_sets'] * 16 // 1024} KiB, inclusive, directory, latency {c['l2_latency']} |
| Store buffer per hart | {c['sb_depth']} entries |
| RAM | {c['ram_size'] // 1024} KiB at 0x{c['ram_base']:08X} |
| Clock (timebase) | {c['clock_hz'] / 1e6:g} MHz |
| Boot | {'SPI flash -> DRAM (' + ('DMA' if 'dma' in D else 'CPU copy') + ')' if 'spi' in D else 'image preloaded in DRAM (debugger or loader)'} |
| Absent devices | {', '.join(absent) if absent else 'none'} (pins tied to idle) |

## Memory map
| Start | End | Block | APB slot | IRQ | Function |
|---|---|---|---|---|---|
{mm}

Any other address below RAM: decode error (AXI SLVERR, load/store access fault).

## Interrupts (PLIC sources)
| Source | Device |
|---|---|
{ir}

## Pins in use
| Block | Pins |
|---|---|
""" + "\n".join(f"| {n} | {pins[n]} |" for n in CATALOG if n in D) + "\n| debug | jtag_tck, jtag_tms, jtag_tdi, jtag_trst_n, jtag_tdo |\n| clock, reset | clk, rst_n |\n"

def filelist(c, out):
    lines = (ROOT / "rtl/soc/soc.f").read_text().splitlines()
    res = []
    for l in lines:
        if l.strip().endswith("rtl/soc/soc_top.sv"):
            res.append(str(out / "rtl/soc_top.sv"))
        else:
            res.append(l)
    return "\n".join(res) + "\n"

def put(path, text):
    """write only when the content changes: an unchanged view keeps its time stamp (no needless model rebuild)"""
    if not path.exists() or path.read_text() != text:
        path.write_text(text)

def generate(cfgpath, out=None):
    c = load(cfgpath)
    c["src"] = str(pathlib.Path(cfgpath).resolve().relative_to(ROOT)) if pathlib.Path(cfgpath).resolve().is_relative_to(ROOT) else str(cfgpath)
    out = pathlib.Path(out) if out else ROOT / "build/socgen" / c["name"]
    for d in ("rtl", "sw", "ipxact", "doc"):
        (out / d).mkdir(parents=True, exist_ok=True)
    src = (ROOT / "tools/socgen/soc_top_template.svt").read_text()
    put(out / "rtl/soc_top.sv", rtl_top(c, src))
    put(out / "soc.f", filelist(c, out))
    put(out / "sw/soc_map.h", soc_map_h(c))
    put(out / "sw/link.ld", link_ld(c))
    put(out / f"sw/{c['name']}.dts", dts(c))
    put(out / f"ipxact/{c['name']}.xml", ipxact(c))
    put(out / "doc/datasheet.md", datasheet(c))
    put(out / "build.env", f"NAME={c['name']}\nHARTS={c['harts']}\nL1_SETS={c['l1_sets']}\nL2_SETS={c['l2_sets']}\n"
                                   f"SB_DEPTH={c['sb_depth']}\nBOOT={c['boot']}\n" + "".join(f"HAS_{n.upper()}={int(n in c['dev'])}\n" for n in CATALOG))
    put(out / "config.json", json.dumps({k: v for k, v in c.items()}, indent=1, default=str))
    return c, out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Silicon Atlas SoC generator")
    ap.add_argument("configs", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true", help="validate only")
    ap.add_argument("--install", action="store_true", help="also copy the generated top to rtl/soc/soc_top.sv (reference config)")
    a = ap.parse_args()
    bad = 0
    for f in a.configs:
        try:
            if a.check:
                load(f); print(f"{f}: OK")
            else:
                c, out = generate(f, a.out)
                if a.install:
                    put(ROOT / "rtl/soc/soc_top.sv", (out / "rtl/soc_top.sv").read_text())
                print(f"{f}: generated {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out} "
                      f"({c['harts']} harts, {len(c['dev'])} devices, boot {c['boot']})")
        except ConfigError as e:
            bad += 1
            print(f"{f}: INVALID\n  " + str(e).replace("\n", "\n  "))
    sys.exit(1 if bad else 0)
