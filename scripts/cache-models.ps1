param([switch]$OcrOnly)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $options = @()
    if ($OcrOnly) { $options += '--ocr-only' }
    & .\.venv\Scripts\python.exe -B scripts/prepare_design.py @options
    if ($LASTEXITCODE -ne 0) { throw 'RapidOCR preparation or synthetic training failed.' }
} finally { Pop-Location }
