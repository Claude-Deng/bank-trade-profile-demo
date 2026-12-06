$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$port = 8000
$url = "http://127.0.0.1:$port/"
$meta = "http://127.0.0.1:$port/v1/meta"

function Test-Health {
    try {
        $r = Invoke-WebRequest $meta -UseBasicParsing -TimeoutSec 2
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Test-Port {
    param([int]$p)
    try {
        $c = New-Object System.Net.Sockets.TcpClient
        $c.Connect("127.0.0.1", $p)
        $c.Close()
        return $true
    } catch { return $false }
}

function Pause-IfInteractive {
    if ($env:DEMO_NO_PAUSE -ne "1" -and [Environment]::UserInteractive) {
        try { Read-Host "press Enter to close" | Out-Null } catch { }
    }
}

try {
    if (Test-Health) {
        Write-Host "server already running: $url" -ForegroundColor Green
    } elseif (Test-Port $port) {
        Write-Host "port $port is in use but $meta is not responding." -ForegroundColor Red
        Write-Host "another program may hold the port, or the server is still starting." -ForegroundColor Yellow
        Write-Host "check: Get-NetTCPConnection -LocalPort $port -State Listen" -ForegroundColor Yellow
        Pause-IfInteractive
        exit 1
    } else {
        $python = Get-Command python -ErrorAction SilentlyContinue
        if (-not $python) { $python = Get-Command py -ErrorAction SilentlyContinue }
        if (-not $python) {
            Write-Host "python not found on PATH." -ForegroundColor Red
            Write-Host "install Python 3.12+ and make sure 'python' works in a terminal." -ForegroundColor Yellow
            Pause-IfInteractive
            exit 1
        }

        Write-Host "starting demo server ($($python.Source)) ..." -ForegroundColor Cyan
        Start-Process -FilePath $python.Source `
            -ArgumentList "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "$port" `
            -WorkingDirectory $root -WindowStyle Minimized

        $ok = $false
        for ($i = 0; $i -lt 60; $i++) {
            Start-Sleep -Milliseconds 500
            if (Test-Health) { $ok = $true; break }
        }
        if (-not $ok) {
            Write-Host "server did not become healthy within 30s." -ForegroundColor Red
            Write-Host "run it in a terminal to see the error:" -ForegroundColor Yellow
            Write-Host "  cd $root" -ForegroundColor Yellow
            Write-Host "  `"$($python.Source)`" -m uvicorn app:app --host 127.0.0.1 --port $port" -ForegroundColor Yellow
            Pause-IfInteractive
            exit 1
        }
        Write-Host "server started: $url" -ForegroundColor Green
    }

    if ($env:DEMO_NOOPEN -ne "1") { Start-Process $url }

    Write-Host ""
    Write-Host "demo url  $url" -ForegroundColor White
    Write-Host "to stop: close the minimized python window, or run  taskkill /IM python.exe /F" -ForegroundColor DarkGray
    Start-Sleep -Seconds 2
} catch {
    Write-Host "launcher error: $($_.Exception.Message)" -ForegroundColor Red
    Pause-IfInteractive
    exit 1
}
