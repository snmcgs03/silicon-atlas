# AI hardware: the Volume 8 examples

| File | What it is | Run |
|---|---|---|
| `llm_bound.py` | first-order LLM inference model: KV cache size, decode tokens per second bounded by bandwidth or compute, prefill time | `python3 llm_bound.py` |
| `mxfp4.py` | FP4 E2M1 with one tensor scale, MX block scale (32, power of two) and NVFP4-like block scale (16, E4M3), against INT8 | `python3 mxfp4.py` (needs `pip install numpy`) |

Change the model and machine numbers at the bottom of `llm_bound.py` to size your own design.
