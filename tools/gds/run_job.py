#!/usr/bin/env python3
"""One RTL-to-layout job inside the OpenROAD-flow-scripts container (called by .github/workflows/gds.yml).

JOB=selftest builds a built-in 8-bit multiply-accumulate and keeps the results as a workflow artifact.
Any other JOB is an id from the site: the design is fetched from $API/api/gds/runner/$JOB and the results
(metrics, reports, layout picture, compressed GDS) are posted back to the same address.
Only stage names are printed: the design and the tool logs stay out of the public Actions log.
"""
import glob, gzip, json, os, re, shutil, subprocess, sys, time, urllib.request, uuid

JOB, API, SECRET = os.environ.get("JOB", "selftest"), os.environ.get("API", "").rstrip("/"), os.environ.get("RUNNER_SECRET", "")
WORK, OUT = "/tmp/gds/design", "/tmp/gds/out"
FLOW = next((d for d in ["/OpenROAD-flow-scripts/flow", os.path.expanduser("~/OpenROAD-flow-scripts/flow")] if os.path.isdir(d)), None)
SELFTEST = dict(top="mac", period=10.0, utilization=40, source="""module mac(input clk, input rst_n, input en,
           input [7:0] a, b, output reg [19:0] acc);
  always @(posedge clk)
    if (!rst_n) acc <= 20'd0;
    else if (en) acc <= acc + a * b;
endmodule
""")

def say(msg): print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def http(method, url, body=None, headers=None):
    req = urllib.request.Request(url, data=body, method=method, headers={"authorization": f"Bearer {SECRET}", "user-agent": "silicon-atlas-runner", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read()

def post_results(status, metrics, log, files):
    if JOB == "selftest":
        os.makedirs(OUT, exist_ok=True)
        json.dump(dict(status=status, metrics=metrics), open(f"{OUT}/result.json", "w"), indent=2)
        open(f"{OUT}/flow-tail.log", "w").write(log)
        say(f"self-test {status}: {json.dumps(metrics)}")
        return
    b = uuid.uuid4().hex
    parts = []
    def field(name, value):
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'.encode() + value.encode() + b"\r\n")
    field("status", status); field("metrics", json.dumps(metrics)); field("log", log[-20000:])
    for name, data in files.items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{name}"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + data + b"\r\n")
    body = b"".join(parts) + f"--{b}--\r\n".encode()
    for attempt in range(3):
        try:
            code, _ = http("POST", f"{API}/api/gds/runner/{JOB}", body, {"content-type": f"multipart/form-data; boundary={b}"})
            say(f"results posted ({code})"); return
        except Exception as e:  # noqa: BLE001
            say(f"post failed ({type(e).__name__}), retrying"); time.sleep(5 * (attempt + 1))
    sys.exit("could not post the results")

def fetch_job():
    if JOB == "selftest": return SELFTEST
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,40}", JOB) or not API.startswith("https://"): sys.exit("bad job or api")
    _, data = http("GET", f"{API}/api/gds/runner/{JOB}")
    return json.loads(data)

def clock_port(src):
    ports = re.findall(r"\binput\b[^;)]*?\b(clk|clock|clk_i|i_clk|clk_in|CLK)\b", src)
    return ports[0] if ports else None

def write_design(job):
    os.makedirs(WORK, exist_ok=True)
    top, period, util = job["top"], float(job["period"]), int(job["utilization"])
    open(f"{WORK}/src.v", "w").write(job["source"])
    clk = clock_port(job["source"])
    sdc = [f"current_design {top}", f"set clk_period {period}"]
    sdc += [f"create_clock -name core_clock -period $clk_period [get_ports {clk}]"] if clk else ["create_clock -name core_clock -period $clk_period"]
    sdc += ["set_clock_uncertainty 0.1 [get_clocks core_clock]",
            f"set_input_delay [expr $clk_period * 0.2] -clock core_clock [delete_from_list [all_inputs] [get_ports {{{clk or '__none__'}}}]]",
            "set_output_delay [expr $clk_period * 0.2] -clock core_clock [all_outputs]",
            "set_load 0.01 [all_outputs]"]
    open(f"{WORK}/constraint.sdc", "w").write("\n".join(sdc) + "\n")
    open(f"{WORK}/config.mk", "w").write("\n".join([
        f"export DESIGN_NAME = {top}", "export DESIGN_NICKNAME = atlas", "export PLATFORM = sky130hd",
        f"export VERILOG_FILES = {WORK}/src.v", f"export SDC_FILE = {WORK}/constraint.sdc",
        f"export CORE_UTILIZATION = {util}", "export PLACE_DENSITY_LB_ADDON = 0.20", "export TNS_END_PERCENT = 100",
        "export SKIP_LAST_GASP = 1", ""]))
    return top, clk

def run_flow():
    log = open(f"{WORK}/flow.log", "w")
    env = dict(os.environ, FLOW_HOME=FLOW)
    cmd = f"cd {FLOW} && (source ../env.sh >/dev/null 2>&1 || true) && make DESIGN_CONFIG={WORK}/config.mk WORK_HOME={WORK}/run"
    t0 = time.time()
    p = subprocess.Popen(["bash", "-c", cmd], stdout=log, stderr=subprocess.STDOUT, env=env)
    stages = ["1_synth", "2_floorplan", "3_place", "4_cts", "5_route", "6_finish"]
    seen = set()
    while p.poll() is None:
        time.sleep(10)
        for s in stages:
            if s not in seen and glob.glob(f"{WORK}/run/logs/sky130hd/atlas/base/{s}*"):
                seen.add(s); say(f"stage {s} ({int(time.time() - t0)} s)")
        if time.time() - t0 > 28 * 60: p.kill(); break
    log.close()
    return p.returncode == 0, int(time.time() - t0)

def metrics_from(run):
    m = {}
    for f in glob.glob(f"{run}/logs/sky130hd/atlas/base/*.json") + glob.glob(f"{run}/reports/sky130hd/atlas/base/*.json"):
        try: d = json.load(open(f))
        except Exception: continue  # noqa: BLE001
        if isinstance(d, dict): m.update({k: v for k, v in d.items() if isinstance(v, (int, float, str)) and len(str(v)) < 80})
    keep = {"finish__timing__setup__ws": "setup_wns_ns", "finish__timing__hold__ws": "hold_wns_ns", "finish__timing__setup__tns": "setup_tns_ns",
            "finish__design__instance__area": "cell_area_um2", "finish__design__instance__count": "instances",
            "finish__design__instance__utilization": "utilization", "finish__design__die__area": "die_area_um2",
            "finish__power__total": "power_w", "detailedroute__route__drc_errors": "drc_errors", "detailedroute__route__wirelength": "wirelength_um",
            "finish__design__instance__count__stdcell": "std_cells", "cts__design__instance__count__setup_buffer": "cts_buffers"}
    out = {v: m[k] for k, v in keep.items() if k in m}
    out["raw_keys"] = len(m)
    return out

def render_png(gds, png):
    script = f"""
import pya
lv = pya.LayoutView()
lv.load_layout({gds!r}, True)
lyp = {os.path.join(FLOW or '', 'platforms/sky130hd/sky130hd.lyp')!r}
import os
if os.path.exists(lyp): lv.load_layer_props(lyp)
lv.set_config('background-color', '#0b1020')
lv.set_config('grid-visible', 'false')
lv.max_hier(); lv.zoom_fit()
lv.save_image({png!r}, 1400, 1400)
"""
    open(f"{WORK}/render.py", "w").write(script)
    kl = shutil.which("klayout") or next(iter(glob.glob("/OpenROAD-flow-scripts/tools/install/*/bin/klayout")), None)
    if not kl: return False
    subprocess.run([kl, "-zz", "-r", f"{WORK}/render.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    return os.path.exists(png)

def main():
    if not FLOW: sys.exit("OpenROAD-flow-scripts not found in this container")
    say(f"job {JOB}")
    job = fetch_job()
    top, clk = write_design(job)
    say(f"top {top}, clock {'port' if clk else 'virtual'}, period {job['period']} ns, utilisation {job['utilization']} %")
    ok, secs = run_flow()
    run = f"{WORK}/run"
    base = lambda kind, name: f"{run}/{kind}/sky130hd/atlas/base/{name}"  # noqa: E731
    tail = open(f"{WORK}/flow.log", errors="replace").read()[-15000:]
    tail = tail.replace(job["source"], "<design>")
    m = metrics_from(run); m["flow_seconds"] = secs
    files = {}
    def add(name, path, gz=False, limit=1_900_000):
        if os.path.exists(path):
            data = open(path, "rb").read()
            if gz: data = gzip.compress(data, 9)
            if len(data) <= limit: files[name] = data
    gds = base("results", "6_final.gds")
    if ok and os.path.exists(gds):
        if render_png(gds, f"{WORK}/layout.png"): add("layout.png", f"{WORK}/layout.png")
        add("final.gds.gz", gds, gz=True)
        add("netlist.v", base("results", "6_final.v"))
        add("timing.rpt", base("reports", "6_finish.rpt"))
        add("drc.rpt", base("reports", "5_route_drc.rpt"))
    add("flow.log", f"{WORK}/flow.log", limit=400_000)
    status = "done" if ok and os.path.exists(gds) else "failed"
    if JOB == "selftest":
        os.makedirs(OUT, exist_ok=True)
        for n, d in files.items(): open(f"{OUT}/{n}", "wb").write(d)
    post_results(status, m, tail, files)
    say(f"{status} in {secs} s")
    if status != "done": sys.exit(1)

if __name__ == "__main__":
    try: main()
    except SystemExit: raise
    except Exception as e:  # noqa: BLE001
        say(f"runner error: {type(e).__name__}")
        try: post_results("failed", {}, f"runner error: {type(e).__name__}: {e}", {})
        except Exception: pass  # noqa: BLE001
        sys.exit(1)
