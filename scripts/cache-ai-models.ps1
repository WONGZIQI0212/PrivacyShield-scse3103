param([string]$Python = '.\.venv\Scripts\python.exe', [string]$ModelDir = 'models')
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Python)) { throw "Python 3.11 environment missing: $Python" }
& $Python scripts/cache-ai-models.py $ModelDir
if ($LASTEXITCODE -ne 0) { throw 'AI model cache failed' }
