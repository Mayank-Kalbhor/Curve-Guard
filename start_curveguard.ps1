$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'Project .venv missing. See README.' }
$env:Path = "C:\Program Files\nodejs;$env:Path"
$node = (Get-Command node.exe).Source
& $python -c "import fastapi,uvicorn,multipart,imageio_ffmpeg,ultralytics,cameratransform,torch,cv2,pandas"
if ($LASTEXITCODE) {throw 'Missing backend dependencies. See README.'}
if (!(Test-Path frontend\node_modules\vite\bin\vite.js)) {throw 'Run npm ci --prefix frontend first.'}
function Find-CurvePort([int]$port) {
    $used = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port
    while ($used -contains $port) { $port++ }
    return $port
}
$api = Find-CurvePort 8000
$web = Find-CurvePort 5173
$env:CURVE_API = "http://127.0.0.1:$api"
$url = "http://127.0.0.1:$web"
$ready = $false
try {
    $server = Start-Process $python -ArgumentList "-m uvicorn backend.main:app --host 127.0.0.1 --port $api" -WindowStyle Hidden -PassThru -RedirectStandardError "backend-$api.log" -RedirectStandardOutput "api-$api.log"
    # Do not pass the optional voice provider token to Vite.
    $savedToken = $env:TWILIO_AUTH_TOKEN
    $env:TWILIO_AUTH_TOKEN = $null
    try {
    $client = Start-Process $node -WorkingDirectory "$PSScriptRoot\frontend" -ArgumentList "node_modules/vite/bin/vite.js --host 127.0.0.1 --port $web --strictPort" -WindowStyle Hidden -PassThru -RedirectStandardError "frontend-$web.log" -RedirectStandardOutput "vite-$web.log"
    } finally { $env:TWILIO_AUTH_TOKEN = $savedToken }
    for($i=0;$i -lt 60;$i++){
        if ($server.HasExited -or $client.HasExited) { break }
        Start-Sleep -Seconds 1
        try {
            if ((Invoke-RestMethod "$env:CURVE_API/api/health" -TimeoutSec 2).service -eq 'CurveGuard' -and (Invoke-RestMethod "$url/api/health" -TimeoutSec 2).service -eq 'CurveGuard' -and (Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) {
                $ready = $true
                Write-Host "CurveGuard AI   $url   API $env:CURVE_API"
                Write-Host "Stop with taskkill /PID $($server.Id) /T /F and taskkill /PID $($client.Id) /T /F"
                break
            }
        } catch {continue}
    }
    if (!$ready) {throw "Startup failed. Check backend-$api.log and frontend-$web.log."}
} finally {
    if (!$ready) {foreach($proc in @($server,$client)){if($proc -and !$proc.HasExited){taskkill /PID $proc.Id /T /F}}}
}
