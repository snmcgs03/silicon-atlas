# Performance models: the Volume 28 examples

| File | What it is | Run |
|---|---|---|
| `cachesim.py` | trace-driven cache model (32 KB, 8-way, 64-byte lines, LRU, write-back); built-in naive and tiled matrix-multiply experiment, or your own trace | `python3 cachesim.py` or `python3 cachesim.py trace.txt` |
| `queue.py` | a single-server queue simulated and compared with M/M/1 theory and Little's law | `python3 queue.py` |

A trace file has one access per line: `R 1000` or `W 1a40` (hexadecimal byte address).
