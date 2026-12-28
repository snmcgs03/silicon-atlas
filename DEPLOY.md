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
| Accounts, reader counts, saved progress | not possible | Pages Functions + D1 in the same project |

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
powershell -ExecutionPolicy Bypass -File tools\release.ps1 -Zip "$HOME\Downloads\silicon-atlas-release21.zip" -Tag v21 -Message "Silicon Atlas release 21"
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
powershell -ExecutionPolicy Bypass -File tools\release.ps1 -Zip "$HOME\Downloads\silicon-atlas-release21.zip" -Tag v21 -Message "Silicon Atlas release 21"
```
Cloudflare rebuilds in about a minute. A pushed branch other than `main` gets a preview address
(`<branch>.silicon-atlas.pages.dev`) to check before merging.

Rebuild the pages after editing `book/`: `python book/build.py` (the full build needs the tools listed in README.md);
after editing only the Workbench (`book/wb/`, `book/workbench.py`): `python tools/wb/build_workbench.py`.
Workbench tests: `bash tools/wb/run_tests.sh` (needs `yosys` and `node`).

## Sign-in, reader count and real layouts (release 16), about 30 minutes, once

Until you do this section the site stays open to everyone, exactly as before. Once the Google sign-in settings
below are in place, **every page needs sign-in**: a reader clicks *Continue with Google*, sees one screen
(name pre-filled, an optional designation, a consent tick) and is in. You get a private **Readers dashboard**
(`/admin`) with counts and the reader list (CSV download). The Workbench's *Place & route (SKY130)* tool also
switches on. Never paste any secret below into a chat or a file in the repository; they go only into the
Cloudflare, Google and GitHub settings pages named here.

What is stored about a reader, and nothing else (the same list is on the site at `/privacy`):

| Stored | Not stored |
|---|---|
| Google account id, verified e-mail, name, picture address | passwords, Google tokens, anything else from the Google account |
| Designation, only if the reader picks one | college, city, phone |
| Consent time, sign-up date, last-seen date, the days they opened the site | page-by-page tracking, advertising cookies |
| Progress and layout jobs | |
| Session: a SHA-256 hash of a random token, 30 days | the token itself |

A reader can erase everything with **My Atlas → Account → Delete my account and data**.

1. **Database.** https://dash.cloudflare.com → **Storage & Databases** → **D1 SQL Database** → **Create** →
   name `silicon-atlas` → **Create**. Open it → **Console**. Open `C:\Users\shash\Documents\silicon-atlas\db\schema.sql`
   in Notepad, copy all of it, paste into the console → **Execute**. Six tables appear: `users`, `sessions`,
   `activity`, `progress`, `jobs`, `job_files`.
2. **Bind it to the site.** **Workers & Pages** → `silicon-atlas` → **Settings** → **Bindings** → **Add** →
   **D1 database** → Variable name `DB` → database `silicon-atlas` → **Save**.
3. **Google sign-in app.** https://console.cloud.google.com → project picker → **New project** → name `Silicon Atlas` → **Create**, and select it.
   - **APIs & Services** → **OAuth consent screen** (shown as **Google Auth Platform**) → **Get started**:
     App name `Silicon Atlas`, support e-mail your Gmail → Audience **External** → contact e-mail your Gmail → agree → **Create**.
   - **Audience** → **Publish app** → **Confirm** (status *In production*; with only name, e-mail and picture
     requested, Google needs no review).
   - **Clients** → **Create client** → Application type **Web application** → name `silicon-atlas` →
     Authorised redirect URIs → **Add URI** → `https://silicon-atlas.pages.dev/api/auth/google/callback` → **Create**.
     Copy the **Client ID** and the **Client secret**.
4. **(For layouts) token that starts layout jobs.** https://github.com/settings/personal-access-tokens/new →
   Token name `silicon-atlas-gds` · Expiration 1 year · Repository access **Only select repositories** →
   `snmcgs03/silicon-atlas` · Permissions → Repository permissions → **Actions: Read and write** → **Generate token** → copy it.
5. **(For layouts) a shared secret between the site and the runner.** In PowerShell:
```powershell
-join ((48..57) + (97..122) | Get-Random -Count 40 | ForEach-Object { [char]$_ })
```
6. **Give the site its settings.** Cloudflare → `silicon-atlas` → **Settings** → **Variables and Secrets** → **Add**
   (Production), one at a time:

| Name | Type | Value |
|---|---|---|
| `GOOGLE_CLIENT_ID` | Text | the Client ID from step 3 |
| `GOOGLE_CLIENT_SECRET` | Secret | the Client secret from step 3 |
| `ADMIN_EMAILS` | Text | your Gmail address (several: separate with commas) |
| `GH_DISPATCH_TOKEN` | Secret | the token from step 4 (layouts only) |
| `RUNNER_SECRET` | Secret | the string from step 5 (layouts only) |

7. **(For layouts) give the runner the same shared secret.** https://github.com/snmcgs03/silicon-atlas/settings/secrets/actions →
   **New repository secret** → Name `RUNNER_SECRET` → the string from step 5 → **Add secret**.
8. **Redeploy** so the settings take effect: Cloudflare → `silicon-atlas` → **Deployments** → the latest one → **⋯** → **Retry deployment**.
9. **Check.** Open https://silicon-atlas.pages.dev/api/health. Expected: `"database": true, "schema": true,
   "googleLogin": true, "ownerSet": true, "signInRequired": true` (and `"layoutJobs": true` if you did steps 4, 5, 7).
10. **Sign in yourself.** Open https://silicon-atlas.pages.dev/ → **Continue with Google** → your Gmail → tick the box → **Continue**.
    Then open https://silicon-atlas.pages.dev/admin : the Readers dashboard (readers, new in 30 days, active today,
    7 and 30 days, by designation, the list, **Download CSV**). It is also linked from **My Atlas → Account**.
11. **(For layouts) test the runner.** https://github.com/snmcgs03/silicon-atlas/actions/workflows/gds.yml →
    **Run workflow** → job `selftest` → **Run workflow**. The first run takes 15-30 minutes and ends with an artifact `selftest-layout`.

To open the site to everyone again without removing anything: add the variable `REQUIRE_SIGNIN` = `0` and redeploy
(sign-in then stays available but optional). With sign-in compulsory, search engines see only the sign-in page.
To test the whole back end on a laptop: `bash tools/api/run.sh` (needs node and wrangler; prints `api 39 passed 0 failed`).

## Release 21: three more tables (ratings, leaderboard, certificates), 2 minutes, once
Cloudflare → **Storage & Databases** → **D1 SQL Database** → `silicon-atlas` → **Console**. Paste and press **Execute**:
```sql
CREATE TABLE IF NOT EXISTS ratings (user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, page TEXT NOT NULL, anchor TEXT NOT NULL, value INTEGER NOT NULL, updated INTEGER NOT NULL, PRIMARY KEY (user_id, page, anchor));
CREATE INDEX IF NOT EXISTS ratings_chapter ON ratings(page, anchor);
CREATE TABLE IF NOT EXISTS board (user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, joined INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS certs (id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, route TEXT NOT NULL, name TEXT NOT NULL, lessons INTEGER NOT NULL, labs INTEGER NOT NULL, issued INTEGER NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS certs_user_route ON certs(user_id, route);
```
If you have not yet run the `reports` table from the Release 20 section, run that too. Check after the release is live:
`/board` shows the leaderboard, every route on `/tracks` has **Get the certificate**, chapters end with **Was this chapter clear?**,
and `/admin` shows a **Chapters** card (most read, most "not clear", drop-off).

## Release 20: one database table, and weekly encrypted backups, about 15 minutes, once

### 1. Add the table for "Report a mistake" (2 minutes)
Cloudflare → **Storage & Databases** → **D1 SQL Database** → `silicon-atlas` → **Console**. Paste this and press **Execute**:
```sql
CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, page TEXT NOT NULL, anchor TEXT NOT NULL, kind TEXT NOT NULL, quote TEXT, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS reports_status ON reports(status, created);
CREATE INDEX IF NOT EXISTS reports_user ON reports(user_id, created);
```
Check: `/admin` now shows a **Reported mistakes** card. Every chapter ends with **Report a mistake in this chapter**.
Until the table exists the button still works for readers, but sending fails with an error.

### 2. Weekly backups of the reader database (10 minutes)
The workflow `.github/workflows/d1-backup.yml` exports the database every Sunday, encrypts it, and keeps it 90 days
as a GitHub Actions artifact. The repository is public, so the file is encrypted with your passphrase before upload.
1. Cloudflare → top-right person icon → **Profile** → **API Tokens** → **Create Token** → **Create Custom Token** →
   name `silicon-atlas-backup` → Permissions: **Account** · **D1** · **Edit** → Account Resources: your account →
   **Continue to summary** → **Create Token**. Copy the token (it is shown once).
2. Your account id: Cloudflare → **Workers & Pages** → the right-hand column shows **Account ID** → copy.
3. Make a passphrase of at least 16 characters and save it in your password manager first. Without it a backup cannot be opened.
4. GitHub → `snmcgs03/silicon-atlas` → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, three times:
   `CLOUDFLARE_API_TOKEN` (the token), `CLOUDFLARE_ACCOUNT_ID` (the id), `BACKUP_PASSPHRASE` (the passphrase).
   Paste each value only into these GitHub boxes, never into a chat or a file.
5. GitHub → **Actions** → **d1-backup** → **Run workflow**. After about a minute the run is green and shows an artifact `d1-backup`.

### Restore a backup (only if something went wrong)
Download the artifact (a zip) from the run page, unzip it to Downloads, then in PowerShell:
```powershell
cd $HOME\Downloads
$f = (Get-ChildItem silicon-atlas-d1-*.sql.gz.enc | Sort-Object Name | Select-Object -Last 1).Name
& "C:\Program Files\Git\usr\bin\openssl.exe" enc -d -aes-256-cbc -pbkdf2 -iter 600000 -in $f -out backup.sql.gz
& "C:\Program Files\Git\usr\bin\gzip.exe" -d -f backup.sql.gz
cd C:\Users\shash\Documents\silicon-atlas
npx.cmd wrangler d1 create silicon-atlas-restored
npx.cmd wrangler d1 execute silicon-atlas-restored --remote --file "$HOME\Downloads\backup.sql"
```
openssl (it comes with Git for Windows) asks for the passphrase. Then point the Pages binding `DB` at `silicon-atlas-restored`
(Cloudflare → the Pages project → **Settings** → **Bindings**) and redeploy with an empty commit:
```powershell
git commit --allow-empty -m "Use restored database"; git push
```
Delete `backup.sql` from Downloads afterwards: it holds readers' names and e-mails.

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
