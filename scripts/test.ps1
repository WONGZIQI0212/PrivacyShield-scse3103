param([switch]$Smoke, [switch]$Browser)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $python = '.\.venv\Scripts\python.exe'
    & $python -B -m pytest backend/tests -q
    if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
    & $python -B scripts/export_contracts.py --check
    if ($LASTEXITCODE -ne 0) { throw 'Contract snapshot drift.' }
    & npm.cmd --prefix frontend test
    if ($LASTEXITCODE -ne 0) { throw 'Frontend tests failed.' }
    & npm.cmd --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    if ($Smoke) {
        & $python -B scripts/design_clip.py
        if ($LASTEXITCODE -ne 0) { throw 'Controlled comparison failed.' }
        & $python -B scripts/smoke_design.py
        if ($LASTEXITCODE -ne 0) { throw 'Provider integration failed.' }
    }
    if ($Browser) {
        & $python -B scripts/smoke_design.py --browser
        if ($LASTEXITCODE -ne 0) { throw 'Real browser integration failed.' }
    }
} finally { Pop-Location }
