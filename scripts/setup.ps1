param([string]$Python, [switch]$UseInstalled)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $venv = '.\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venv)) {
        if ($UseInstalled) { throw 'No local .venv. Run setup without -UseInstalled.' }
        if ($Python) {
            & $Python -m venv .venv
        } else {
            & py -3.11 -m venv .venv
        }
        if ($LASTEXITCODE -ne 0) { throw 'Use -Python with the path to Python 3.11 or 3.12.' }
    }
    & $venv -B -c "import sys; sys.exit(0 if sys.version_info[:2] in ((3,11),(3,12)) else 1)"
    if ($LASTEXITCODE -ne 0) { throw 'This profile uses Python 3.11 or 3.12.' }
    & node -e "const [major,minor]=process.versions.node.split('.').map(Number); process.exit(major>22||(major===22&&minor>=12)?0:1)"
    if ($LASTEXITCODE -ne 0) { throw 'Node 22.12 or later is required.' }
    if (-not $UseInstalled) {
        & $venv -B -m pip install --no-cache-dir --no-compile -r backend/requirements-design.txt
        if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
        & npm.cmd --prefix frontend ci --ignore-scripts --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    }
    & $venv -B -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Incompatible Python dependencies.' }
    & $venv -B -c "import av,fastapi,uvicorn,websockets; print('FFmpeg libraries', av.library_versions)"
    if ($LASTEXITCODE -ne 0) { throw 'Missing Design runtime dependencies.' }
    foreach ($tool in @('ffmpeg','ffprobe')) {
        if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
            Write-Warning "$tool CLI missing. PyAV handles Design decoding. The full export stack is unavailable."
        }
    }
    & "$PSScriptRoot\cache-models.ps1"
    Write-Output 'Setup complete. Run .\scripts\test.ps1 -Smoke and then start the two run scripts in separate terminals.'
} finally { Pop-Location }
