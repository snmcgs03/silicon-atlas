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
Expand-Archive -Path "$HOME\Downloads\silicon-atlas-release16.zip" -DestinationPath . -Force
powershell -ExecutionPolicy Bypass -File tools\release.ps1 -Zip "$HOME\Downloads\silicon-atlas-release16.zip" -Tag v16 -Message "Silicon Atlas release 16"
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

## Accounts and real layouts (release 16), about 25 minutes, once

Everything on the site keeps working without this section. Doing it switches on two things: **Sign in with GitHub**
(progress saved across devices, an optional public profile) and the Workbench's **Place & route (SKY130)** tool
(real OpenROAD layouts, run free on GitHub Actions). Never paste any of the secrets below into a chat or a file
in the repository; they go only into the Cloudflare and GitHub settings pages named here.

What is stored about a reader, and nothing else:

| Stored | Not stored |
|---|---|
| GitHub numeric id, login, display name, avatar address | e-mail, password, GitHub token (used once at sign-in, then discarded) |
| Progress (lessons read, problems solved, interview marks) | anything from the reader's GitHub account (no scopes are requested) |
| Layout jobs: the Verilog submitted and the results, for that reader only | IP addresses or tracking cookies |
| Session: a SHA-256 hash of a random token, 30 days | the token itself |

A reader can erase everything with **My Atlas → Account → Delete account** (`DELETE /api/me`).

1. **Database.** https://dash.cloudflare.com → **Storage & Databases** → **D1 SQL Database** → **Create** →
   name `silicon-atlas` → **Create**. Open it → **Console**. Open `C:\Users\shash\Documents\silicon-atlas\db\schema.sql`
   in Notepad, copy all of it, paste into the console → **Execute**. Five tables appear: `users`, `sessions`, `progress`,
   `jobs`, `job_files`.
2. **Bind it to the site.** **Workers & Pages** → `silicon-atlas` → **Settings** → **Bindings** → **Add** →
   **D1 database** → Variable name `DB` → database `silicon-atlas` → **Save**.
3. **GitHub sign-in app.** https://github.com/settings/developers → **OAuth Apps** → **New OAuth App**:
   Application name `Silicon Atlas` · Homepage URL `https://silicon-atlas.pages.dev` ·
   Authorization callback URL `https://silicon-atlas.pages.dev/api/auth/callback` → **Register application**.
   Copy the **Client ID**. Click **Generate a new client secret** and copy it (it is shown once).
4. **Token that starts layout jobs.** https://github.com/settings/personal-access-tokens/new → Token name
   `silicon-atlas-gds` · Expiration 1 year · Repository access **Only select repositories** → `snmcgs03/silicon-atlas` ·
   Permissions → Repository permissions → **Actions: Read and write** (nothing else) → **Generate token** → copy it.
5. **A shared secret between the site and the runner.** In PowerShell:
```powershell
-join ((48..57) + (97..122) | Get-Random -Count 40 | ForEach-Object { [char]$_ })
```
   Copy the 40-character result.
6. **Give the site its settings.** Cloudflare → `silicon-atlas` → **Settings** → **Variables and Secrets** → **Add**
   (Production), one at a time:

| Name | Type | Value |
|---|---|---|
| `GITHUB_CLIENT_ID` | Text | the Client ID from step 3 |
| `GITHUB_CLIENT_SECRET` | Secret | the client secret from step 3 |
| `GH_DISPATCH_TOKEN` | Secret | the token from step 4 |
| `RUNNER_SECRET` | Secret | the string from step 5 |

7. **Give the runner the same shared secret.** https://github.com/snmcgs03/silicon-atlas/settings/secrets/actions →
   **New repository secret** → Name `RUNNER_SECRET` → the same string from step 5 → **Add secret**.
8. **Redeploy** so the settings take effect: Cloudflare → `silicon-atlas` → **Deployments** → the latest one →
   **⋯** → **Retry deployment**.
9. **Check.** Open https://silicon-atlas.pages.dev/api/health. Expected:
   `"database": true, "schema": true, "githubLogin": true, "layoutJobs": true`. A `false` names the step to redo.
10. **Test the layout runner by itself.** https://github.com/snmcgs03/silicon-atlas/actions/workflows/gds.yml →
    **Run workflow** → job `selftest` → **Run workflow**. The first run downloads the OpenROAD container (a few GB) and
    takes 15-30 minutes; it ends green with an artifact `selftest-layout` holding `layout.png` and the reports.
11. **Use it.** Open https://silicon-atlas.pages.dev/me.html → **Sign in with GitHub**. Then the Workbench →
    **Place & route (SKY130)** → **Run**. Limits: 5 layouts a day per reader, one at a time, 24 KB of Verilog, 40 minutes.

If the token in step 4 expires, layout jobs stop with "dispatch failed"; make a new token and replace `GH_DISPATCH_TOKEN`.
To test the whole API on a laptop without Cloudflare or GitHub: `bash tools/api/run.sh` (needs node and wrangler;
prints `api 31 passed 0 failed`).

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
