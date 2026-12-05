$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$port = 8000
$url = "http://127.0.0.1:$port/"

function Test-Port {
    param([int]$p)
    try {
        $c = New-Object System.Net.Sockets.TcpClient
        $c.Connect("127.0.0.1", $p)
        $c.Close()
        return $true
    } catch { return $false }
}

if (-not (Test-Port $port)) {
    Write-Host "starting demo server ..." -ForegroundColor Cyan
    Start-Process -FilePath "python" `
        -ArgumentList "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "$port" `
        -WorkingDirectory $root -WindowStyle Minimized

    $ok = $false
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        if (Test-Port $port) { $ok = $true; break }
    }
    if (-not $ok) {
        Write-Host "server did not start. run manually to see the error:" -ForegroundColor Red
        Write-Host "  cd $root" -ForegroundColor Yellow
        Write-Host "  python -m uvicorn app:app --host 127.0.0.1 --port $port" -ForegroundColor Yellow
        Read-Host "press Enter to close"
        exit 1
    }
    Write-Host "server started: $url" -ForegroundColor Green
} else {
    Write-Host "server already running: $url" -ForegroundColor Green
}

if ($env:DEMO_NOOPEN -ne "1") { Start-Process $url }

Write-Host ""
Write-Host "demo url  $url" -ForegroundColor White
Write-Host "to stop: close the minimized python window, or run  taskkill /IM python.exe /F" -ForegroundColor DarkGray
Start-Sleep -Seconds 2
