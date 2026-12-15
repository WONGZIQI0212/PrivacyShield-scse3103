param([switch]$OcrSmoke, [switch]$DesignDemo, [string]$Python = '.\.venv311\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
        throw 'Python 3.11 environment not found. See docs/P1_RECORDED_EVALUATION.md.'
    }
    & $Python -B -m pytest backend/tests/ai -q -p no:cacheprovider
    if ($LASTEXITCODE -ne 0) { throw 'P1 AI regression tests failed.' }
    if ($OcrSmoke) {
        & $Python -B scripts/smoke-ai-models.py
        if ($LASTEXITCODE -ne 0) { throw 'CPU OCR smoke failed. Check the local model cache.' }
    }
    if ($DesignDemo) {
        & $Python -B scripts/design_clip.py --models models --engine rapidocr
        if ($LASTEXITCODE -ne 0) { throw 'Synthetic Design demo failed.' }
    }
} finally {
    Pop-Location
}
