#!/usr/bin/env python3
"""Point the whole site at a new public address (canonical links, social cards, sitemap, the github.io redirect).
   python3 tools/set_site_url.py https://silicon-atlas.pages.dev/
Rewrites the built pages and the build sources, so a later full build keeps the address."""
import re, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
new = sys.argv[1].rstrip("/") + "/"
if not re.match(r"^https://[a-z0-9.-]+/$", new): sys.exit("give an address like https://silicon-atlas.pages.dev/")
files = [*ROOT.glob("*.html"), ROOT / "sitemap.xml", ROOT / "robots.txt", ROOT / "README.md", ROOT / "CITATION.cff",
         ROOT / "book" / "build.py", ROOT / "book" / "sitepages.py", ROOT / "DEPLOY.md"]
pat = re.compile(r"https://(snmcgs03\.github\.io/silicon-atlas|[a-z0-9-]+\.pages\.dev|[a-z0-9.-]*siliconatlas[a-z0-9.-]*)/")
n = 0
for f in files:
    if not f.exists(): continue
    s = f.read_text(); t = pat.sub(new, s)
    t = re.sub(r"var SA_HOME='[^']*'", f"var SA_HOME='{new}'", t)
    if t != s: f.write_text(t); n += 1
print(f"{n} files now point at {new}")
