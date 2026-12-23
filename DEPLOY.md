# Deploying Silicon Atlas

The source lives on GitHub (`github.com/snmcgs03/silicon-atlas`); the website is served by **Cloudflare Pages**
at `https://silicon-atlas.pages.dev/`, rebuilt automatically on every `git push`. The old GitHub Pages address
(`snmcgs03.github.io/silicon-atlas`) stays switched on and forwards every page to the same page on Cloudflare,
so links already shared keep working.

| | GitHub Pages | Cloudflare Pages (used) |
|---|---|---|
| Traffic | 100 GB/month soft limit | static requests free and unlimited |
| Response headers (`_headers`) | not possible | security and cache headers set |
| Redirects (`_redirects`) | not possible | short names (`/workbench`, `/lab`) and old paths |
| Not-found page | site-wide | `404.html` |
| Largest file | 100 MB | 25 MiB (the biggest here: ngspice, 19.4 MiB) |
| Preview of a branch before merging | no | every branch gets its own preview address |
| Visitor numbers | none | Web Analytics, free, no cookies |
| Later: accounts, saved progress, comments | not possible | Workers + D1 in the same project |

Every tool on the site (Yosys, ngspice, the Workbench engine) runs in the reader's browser; the host only serves files.

## First time on a Windows laptop (PowerShell), about 15 minutes

The repository lives in `C:\Users\shash\Documents\silicon-atlas` (outside OneDrive, so OneDrive does not fight Git).

1. Tools (skip any that `git --version` / `python --version` already shows):
```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
```
   Close and reopen PowerShell after installing.
2. Who you are in Git (the e-mail must be the one on your GitHub account, so commits show as yours):
```powershell
git config --global user.name "Shashank Nadig M"
git config --global user.email "the e-mail on your GitHub account"
git config --global core.autocrlf false
```
3. Get the repository:
```powershell
cd C:\Users\shash\Documents
git clone https://github.com/snmcgs03/silicon-atlas.git
cd C:\Users\shash\Documents\silicon-atlas
```
   The first push opens a browser window to sign in to GitHub (Git Credential Manager).
4. Publish the release zip from Downloads:
```powershell
cd C:\Users\shash\Documents\silicon-atlas
Expand-Archive -Path "$HOME\Downloads\silicon-atlas-release15.zip" -DestinationPath . -Force
powershell -ExecutionPolicy Bypass -File tools\release.ps1 -Zip "$HOME\Downloads\silicon-atlas-release15.zip" -Tag v15 -Message "Silicon Atlas release 15: Cloudflare Pages, 15-tool Workbench"
```
5. https://dash.cloudflare.com → **Workers & Pages** → **Create** → **Pages** tab → **Connect to Git** → GitHub →
   allow access to `snmcgs03/silicon-atlas` → **Begin setup**.
6. Project name: `silicon-atlas` · Production branch: `main` · Framework preset: **None** ·
   Build command: *(leave empty)* · Build output directory: `/` → **Save and Deploy**.
7. Open `https://silicon-atlas.pages.dev/` and check: the home page, a volume, the Proving Ground (run one problem),
   the Workbench (Simulate, then SPICE).
8. If Cloudflare gave a different address (the name was taken, for example `silicon-atlas-abc.pages.dev`), point the site at it:
```powershell
cd C:\Users\shash\Documents\silicon-atlas
python tools\set_site_url.py https://silicon-atlas-abc.pages.dev/
git add -A; git commit -m "Site address"; git push
```
9. Cloudflare → the project → **Metrics** → **Web Analytics** → Enable (visitor counts, no cookies).
10. GitHub → the repository → gear icon next to **About** → Website: `https://silicon-atlas.pages.dev/`.
11. Keep GitHub Pages on (Settings → Pages: branch `main`, folder `/`): its pages now forward to Cloudflare.

## Every later release

Download the new zip to Downloads, then (change the zip name, tag and message):
```powershell
cd C:\Users\shash\Documents\silicon-atlas
powershell -ExecutionPolicy Bypass -File tools\release.ps1 -Zip "$HOME\Downloads\silicon-atlas-release16.zip" -Tag v16 -Message "Silicon Atlas release 16"
```
Cloudflare rebuilds in about a minute. A pushed branch other than `main` gets a preview address
(`<branch>.silicon-atlas.pages.dev`) to check before merging.

Rebuild the pages after editing `book/`: `python book/build.py` (the full build needs the tools listed in README.md);
after editing only the Workbench (`book/wb/`, `book/workbench.py`): `python tools/wb/build_workbench.py`.
Workbench tests: `bash tools/wb/run_tests.sh` (needs `yosys` and `node`).

## A custom domain later (optional, about Rs 800 a year)

Buy a domain (for example `siliconatlas.in`), then Cloudflare → the project → **Custom domains** → Set up a domain,
and run `python3 tools/set_site_url.py https://siliconatlas.in/`. The `pages.dev` address keeps working.

## What protects your authorship

| Measure | In the repository |
|---|---|
| Copyright notice | `NOTICE`, page footers, every volume header (Author) |
| Licences that require credit | `LICENSE` (Apache-2.0, code), `LICENSE-TEXT.md` (CC BY-SA 4.0, text and figures): anyone reusing must name you and keep the notice |
| How to cite | `CITATION.cff` (GitHub shows a "Cite this repository" button) |
| Dated history | Git commits and tags; a Zenodo DOI at the public release |
| Third-party code kept separate | `ip/` with its own licences (`ip/README.md`) |
