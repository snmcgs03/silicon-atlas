# Third-party engines used by the Workbench (served from here so they load fast and offline)

| File | What | Version | Licence |
|---|---|---|---|
| `eecircuit-engine.mjs` | ngspice 45 compiled to WebAssembly (EEcircuit engine) | eecircuit-engine 1.9.0 | MIT (`LICENSE-eecircuit-engine.txt`); ngspice: BSD-3-Clause |
| `netlistsvg.bundle.js`, `netlistsvg-default.svg` | draws Yosys JSON netlists as schematics | netlistsvg 1.0.2 | MIT (`LICENSE-netlistsvg.txt`) |
| `elk.bundled.js` | Eclipse Layout Kernel, the graph layout netlistsvg uses | elkjs 0.3.0 | EPL-1.0 (`LICENSE-elkjs.txt`) |

Yosys itself (YoWASP, ISC licence) is loaded from jsDelivr because its WebAssembly file is larger than 25 MiB.
Update: `npm pack <package>@<version>` and copy the same files.
