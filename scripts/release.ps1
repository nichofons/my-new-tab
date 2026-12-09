<#
.SYNOPSIS
  Builds the extension and has Mozilla sign it (unlisted), so release Firefox keeps it installed.

.DESCRIPTION
  Reads WEB_EXT_API_KEY and WEB_EXT_API_SECRET from .env (set them under Settings -> Secrets, or by hand),
  bumps the patch version in extension\manifest.json (Mozilla signs each version once), builds the page,
  and runs web-ext sign. The signed .xpi lands in web-ext-artifacts\: open it with Firefox to install or update.

.EXAMPLE
  .\scripts\release.ps1             # bump 0.1.0 -> 0.1.1, build, sign
  .\scripts\release.ps1 -NoBump     # sign the current version again (only if the last attempt failed)
#>
param([switch]$NoBump)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# Signing keys from .env, without echoing them.
$envFile = Join-Path $Root '.env'
$keys = @{}
if (Test-Path $envFile) {
  foreach ($line in Get-Content $envFile) {
    if ($line -match '^\s*(WEB_EXT_API_KEY|WEB_EXT_API_SECRET)\s*=\s*(.*?)\s*$') { $keys[$Matches[1]] = $Matches[2].Trim('"', "'") }
  }
}
if (-not $keys['WEB_EXT_API_KEY'] -or -not $keys['WEB_EXT_API_SECRET']) {
  Write-Host 'No signing keys yet. Make them at https://addons.mozilla.org/developers/addon/api/key/' -ForegroundColor Yellow
  Write-Host 'and paste them under Settings -> Secrets -> Firefox signing (or into .env), then run this again.'
  exit 1
}

$manifestPath = Join-Path $Root 'extension\manifest.json'
$text = Get-Content $manifestPath -Raw
if (-not ($text -match '"version":\s*"(\d+)\.(\d+)\.(\d+)"')) { throw 'No version in extension\manifest.json' }
$version = "$($Matches[1]).$($Matches[2]).$($Matches[3])"
if (-not $NoBump) {
  $next = "$($Matches[1]).$($Matches[2]).$([int]$Matches[3] + 1)"
  $text = $text -replace '"version":\s*"\d+\.\d+\.\d+"', "`"version`": `"$next`""
  [IO.File]::WriteAllText($manifestPath, $text)  # keeps the file's line endings and no BOM
  Write-Host "Version $version -> $next"
  $version = $next
}

npm run build
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }

$env:WEB_EXT_API_KEY = $keys['WEB_EXT_API_KEY']
$env:WEB_EXT_API_SECRET = $keys['WEB_EXT_API_SECRET']
try {
  npx web-ext sign --source-dir extension --channel unlisted --artifacts-dir web-ext-artifacts
  if ($LASTEXITCODE -ne 0) { throw 'Signing failed (see above). Fix it and run again with -NoBump.' }
} finally {
  Remove-Item env:WEB_EXT_API_KEY, env:WEB_EXT_API_SECRET -ErrorAction SilentlyContinue
}

$xpi = Get-ChildItem (Join-Path $Root 'web-ext-artifacts') -Filter '*.xpi' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Write-Host "Signed $version`: $($xpi.FullName)" -ForegroundColor Green
Write-Host 'Open it with Firefox (drag it onto a Firefox window) to install or update.'
