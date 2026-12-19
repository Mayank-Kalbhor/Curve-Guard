$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match ' -m uvicorn backend\.main:app ' -and $_.ExecutablePath -like "$PSScriptRoot\*" }) {
    throw 'Stop the existing CurveGuard server and Vite client with their original launcher stop commands before starting voice mode.'
}
$env:TWILIO_ACCOUNT_SID = (Read-Host 'Twilio account SID').Trim()
$env:TWILIO_FROM_NUMBER = (Read-Host 'Voice-enabled Twilio caller number with country code, starting with +').Trim()
$secret = Read-Host 'Twilio auth token (hidden)' -AsSecureString
try {
    $env:TWILIO_AUTH_TOKEN = [System.Net.NetworkCredential]::new('', $secret).Password
    & "$PSScriptRoot\start_curveguard.ps1"
} finally {
    $secret.Dispose()
    $env:TWILIO_AUTH_TOKEN = $null
    $env:TWILIO_ACCOUNT_SID = $null
    $env:TWILIO_FROM_NUMBER = $null
}

