$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    Write-Output 'Private Design provider: http://127.0.0.1:8000/api/v1/health'
    & .\.venv\Scripts\python.exe -B -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 1 --ws websockets --ws-max-size 1500000 --ws-max-queue 1 --no-access-log
    if ($LASTEXITCODE -ne 0) { throw 'Backend stopped with an error.' }
} finally { Pop-Location }
