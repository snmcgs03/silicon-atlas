"""What does one chip cost, and what must it sell for? A first-order unit-cost and break-even model
(Silicon Atlas, Volume 16). All inputs are assumptions to replace with your own quotes.
usage: python3 chipcost.py"""
import math

def dies_per_wafer(die_mm2, wafer_mm=300, edge_mm=3):
    """Gross dies: wafer area over die area, minus the partial dies lost at the edge (a standard approximation)."""
    d = wafer_mm - 2 * edge_mm
    return int(math.pi * (d / 2) ** 2 / die_mm2 - math.pi * d / math.sqrt(2 * die_mm2))

def yield_nb(die_mm2, d0_per_cm2, alpha=3.0):
    """Negative-binomial yield with clustering parameter alpha (Poisson is the limit of large alpha)."""
    return (1 + die_mm2 / 100 * d0_per_cm2 / alpha) ** (-alpha)

def unit_cost(p):
    gross = dies_per_wafer(p["die_mm2"])
    y = yield_nb(p["die_mm2"], p["d0"])
    die = p["wafer_cost"] / (gross * y)
    packaged = (die + p["package"] + p["test"]) / p["final_yield"]
    return gross, y, die, packaged

def report(name, p):
    gross, y, die, unit = unit_cost(p)
    print(f"\n{name}")
    print(f"  {p['die_mm2']} mm2 die, {gross} gross dies per 300 mm wafer, die yield {100 * y:.1f}%")
    print(f"  good die ${die:.2f}; packaged and tested ${unit:.2f}")
    print(f"  {'volume':>10} {'NRE per unit':>13} {'total per unit':>15} {'price at 55% gross margin':>27}")
    for vol in p["volumes"]:
        nre = p["nre"] / vol
        total = unit + nre
        print(f"  {vol:>10,} {nre:>13.2f} {total:>15.2f} {total / (1 - 0.55):>27.2f}")

report("A 28 nm microcontroller-class SoC (illustrative)", dict(
    die_mm2=12, wafer_cost=3000, d0=0.10, package=0.15, test=0.08, final_yield=0.98,
    nre=4_000_000, volumes=[1_000_000, 10_000_000, 50_000_000]))
report("A 5 nm accelerator die (illustrative)", dict(
    die_mm2=400, wafer_cost=17000, d0=0.10, package=150, test=40, final_yield=0.95,
    nre=150_000_000, volumes=[50_000, 200_000, 1_000_000]))
