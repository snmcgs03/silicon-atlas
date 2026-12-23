# Publish a Silicon Atlas release from Windows PowerShell.
#   powershell -ExecutionPolicy Bypass -File tools\release.ps1 -Zip "$HOME\Downloads\silicon-atlas-release15.zip" -Tag v15 -Message "Silicon Atlas release 15"
# Unpacks the release zip over this repository, shows what changed, commits as you, tags and pushes.
# Cloudflare Pages redeploys the site from the push in about a minute.
param(
  [Parameter(Mandatory = $true)][string]$Zip,
  [Parameter(Mandatory = $true)][string]$Tag,
  [Parameter(Mandatory = $true)][string]$Message
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
if (-not (Test-Path $Zip)) { throw "Zip not found: $Zip" }
if (-not (git config user.email)) { throw 'Set your GitHub e-mail first: git config --global user.email "the e-mail on your GitHub account"' }
git pull --ff-only
Expand-Archive -Path $Zip -DestinationPath $repo -Force
git add -A
git status --short | Select-Object -First 40
$n = (git status --short | Measure-Object).Count
if ($n -eq 0) { Write-Host 'Nothing changed: this release is already in the repository.'; exit 0 }
git commit -m $Message
git log -1 --format='Commit by: %an <%ae>'
if (git tag --list $Tag) { Write-Host "Tag $Tag exists already; pushing without a new tag." } else { git tag -a $Tag -m $Message }
git push origin HEAD --tags
Write-Host "Pushed $n changed files. Site: https://silicon-atlas.pages.dev/ (Cloudflare rebuilds in about a minute)."
