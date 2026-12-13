# Remove only expired Design jobs. Never purge models, unexpired jobs or recordings.
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    & .\.venv\Scripts\python.exe -B -c "from pathlib import Path; from backend.app.storage.store import Store; print('Expired jobs removed:', len(Store(Path('backend/private')).cleanup()))"
    if ($LASTEXITCODE -ne 0) { throw 'Expired job cleanup failed.' }
} finally { Pop-Location }
