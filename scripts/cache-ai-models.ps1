param([string]$Python = '.\.venv311\Scripts\python.exe', [string]$ModelDir = 'models')
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Python)) { throw "Python 3.11 environment missing: $Python" }
$env:PYTHONIOENCODING = 'utf-8'
& $Python scripts/cache-ai-models.py $ModelDir
if ($LASTEXITCODE -ne 0) { throw 'AI model cache failed' }
