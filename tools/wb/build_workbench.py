#!/usr/bin/env python3
"""Rebuild only playground.html (the Workbench) without the full book build: python3 tools/wb/build_workbench.py"""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "book"))
import build, sitepages
ctx = dict(page=build.page, css=(ROOT / "book" / "style.css").read_text())
(ROOT / "playground.html").write_text(sitepages.page_playground(ctx))
print("wrote playground.html")
