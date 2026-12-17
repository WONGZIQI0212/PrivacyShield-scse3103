# Supply a certificate trusted by the phone. Keep its key outside frontend/dist.
param(
    [Parameter(Mandatory)][string]$Hostname,
    [Parameter(Mandatory)][string]$Certificate,
    [Parameter(Mandatory)][string]$PrivateKey,
    [string]$BindAddress = '127.0.0.1',
    [ValidateRange(1,65535)][int]$Port = 8443
)
$ErrorActionPreference = 'Stop'
if ($Hostname -notmatch '^[A-Za-z0-9][A-Za-z0-9.-]*$') { throw 'Expected a hostname or IPv4 address.' }
$cert = (Resolve-Path -LiteralPath $Certificate).Path
$key = (Resolve-Path -LiteralPath $PrivateKey).Path
$oldOrigin = $env:PRIVACYSHIELD_HTTPS_ORIGIN
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $dist = (Resolve-Path -LiteralPath frontend/dist).Path
    if ($key.StartsWith("$dist\", [StringComparison]::OrdinalIgnoreCase)) { throw 'Key inside public directory.' }
    $env:PRIVACYSHIELD_HTTPS_ORIGIN = "https://$Hostname"
    if ($Port -ne 443) { $env:PRIVACYSHIELD_HTTPS_ORIGIN += ":$Port" }
    & .\.venv\Scripts\python.exe -B -m uvicorn backend.app.main:app --host $BindAddress --port $Port --workers 1 --ws websockets --ws-max-size 1500000 --ws-max-queue 1 --no-access-log --ssl-certfile $cert --ssl-keyfile $key
    if ($LASTEXITCODE -ne 0) { throw 'HTTPS provider failed.' }
} finally {
    $env:PRIVACYSHIELD_HTTPS_ORIGIN = $oldOrigin
    Pop-Location
}
