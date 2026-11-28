# Deploying Silicon Atlas

## Option A (recommended): everything on GitHub, website on GitHub Pages

One repository holds the source and serves the website:
`https://YOUR-USERNAME.github.io/silicon-atlas/` (the book), `https://github.com/YOUR-USERNAME/silicon-atlas` (the source).

Important: on a free GitHub account, Pages works only for a **public** repository, and a Pages site is
always public. Use Option A when you are ready to publish; until then use the private route in the sections below.

1. github.com → **New repository** → name `silicon-atlas` → **Public** → no README → Create.
2. In Git Bash:

```bash
cd /c/Users/DELL/Desktop/silicon-atlas/repo
git init -b main
git config user.name  "Shashank Nadig M"
git config user.email "your-github-email@example.com"
git add .
git commit -m "Silicon Atlas 11.1"
git tag -a v11.1 -m "Silicon Atlas release 11.1"
git remote add origin https://github.com/YOUR-USERNAME/silicon-atlas.git
git push -u origin main --tags
```

3. Repository → **Settings → Pages** → Source: **Deploy from a branch** → Branch: `main`, folder `/ (root)` → Save.
4. After about a minute the book is live at `https://YOUR-USERNAME.github.io/silicon-atlas/`.
   Put that address in the repository's About box (gear icon → Website).
5. Every later change: `python3 book/build.py`, then `git add . && git commit -m "..." && git push`: the site updates itself.

`.nojekyll` (empty file, already in the repository) tells Pages to serve the files as they are.
The CI workflow (`.github/workflows/ci.yml`) is manual: run it from the Actions tab and turn on automatic runs once it passes on GitHub.

## Option B: private first (GitHub private + Cloudflare Pages with a password)

Two things to publish, from one folder:

| What | Where it goes | Why |
|---|---|---|
| The repository (RTL, tools, tests, book sources) | GitHub, your account | dated history that shows who built it and when; releases; issues |
| The website (`index.html` + `vol0.html` … `vol16.html`) | Cloudflare Pages (or GitHub Pages) | free hosting, HTTPS, your own address |

The website files are already built and sit at the top of the repository. No build step is needed to host them.

---

## 0. Unzip and look at it locally (Windows)

1. Unzip `silicon-atlas.zip` to `C:\Users\DELL\Desktop\silicon-atlas`. You get a folder `repo`.
2. Double-click `C:\Users\DELL\Desktop\silicon-atlas\repo\index.html`. The whole book opens offline in the browser.

## 1. Put the repository on GitHub, private first

Install Git for Windows (git-scm.com) if it is not installed. Then in **Git Bash**:

```bash
cd /c/Users/DELL/Desktop/silicon-atlas/repo
git init -b main
git config user.name  "Shashank Nadig M"
git config user.email "your-github-email@example.com"
git add .
git commit -m "Silicon Atlas 11.1"
git tag -a v11.1 -m "Silicon Atlas release 11.1"
```

On github.com: **New repository** → name `silicon-atlas` → **Private** → do not add a README (the repo has one) → Create. Then:

```bash
git remote add origin https://github.com/YOUR-USERNAME/silicon-atlas.git
git push -u origin main --tags
```

From now on every change is a commit with a date. That history is your best everyday evidence of who built what, and when.

Optional, stronger: sign commits (GitHub → Settings → SSH and GPG keys; `git config commit.gpgsign true`), so each commit shows "Verified".

## 2. Put the website online, private until you are ready

**Cloudflare Pages, direct upload (simplest):**

1. dash.cloudflare.com → Workers & Pages → Create → Pages → **Upload assets**.
2. Project name: `silicon-atlas`, giving the address `https://silicon-atlas.pages.dev`.
3. Upload these 18 files only: `index.html`, `vol0.html` … `vol16.html` (from `repo`).
4. Deploy.

While it is private, protect it with a password (StatiCrypt, the same tool used for the SwadesIC notebook), on copies of the files:

```bash
npm install -g staticrypt
mkdir -p /c/Users/DELL/Desktop/silicon-atlas/site && cd /c/Users/DELL/Desktop/silicon-atlas/repo
cp index.html vol*.html ../site/
cd ../site && staticrypt *.html -p "YOUR-PASSWORD" --short -d .
```

Upload the files from `site` instead. Remove the password later by uploading the plain files.

**Or connect GitHub (automatic on every push):** Cloudflare Pages → Connect to Git → pick `silicon-atlas` → build command: *(empty)* → output directory: `/` → Save. Every `git push` redeploys. This serves the whole repository folder, so use it only once the repository itself is public.

## 3. When you decide to make it public

| Step | Action |
|---|---|
| 1 | GitHub → repository → Settings → Change visibility → Public |
| 2 | GitHub → Releases → Draft release from tag `v11.1` |
| 3 | zenodo.org → log in with GitHub → enable the `silicon-atlas` repository → publish a new GitHub release. Zenodo archives it permanently with a DOI (a citable, dated record). |
| 4 | Add the DOI badge to README.md |
| 5 | Upload the plain (not encrypted) site files to Cloudflare Pages; optionally add your own domain (Pages → Custom domains) |

## 4. Updating later

```bash
cd /c/Users/DELL/Desktop/silicon-atlas/repo
python3 book/build.py          # rebuild the website files after editing book/
git add . && git commit -m "describe the change" && git push
```

Then re-upload the 18 HTML files (direct upload) or let Pages redeploy (Git-connected).

## What protects your authorship

| Measure | In the repository |
|---|---|
| Copyright notice | `NOTICE`, page footers, every volume header (Author) |
| Licences that require credit | `LICENSE` (Apache-2.0, code), `LICENSE-TEXT.md` (CC BY-SA 4.0, text and figures): anyone reusing must name you and keep the notice |
| How to cite | `CITATION.cff` (GitHub shows a "Cite this repository" button) |
| Dated history | Git commits and tags; a Zenodo DOI at the public release |
| Third-party code kept separate | `ip/` with its own licences (`ip/README.md`) |
