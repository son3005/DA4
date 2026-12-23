<#
.SYNOPSIS
    Khởi động Database bằng Docker (profile db), còn Backend và Frontend chạy trực tiếp trên máy local.
#>

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  GLPO / DA4 - KHOI DONG HE THONG (DB DOCKER + LOCAL APP)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Khoi dong Database PostgreSQL bang Docker
Write-Host "[1/3] Dang khoi dong PostgreSQL (Docker profile: db)..." -ForegroundColor Yellow
docker compose --profile db up -d
if ($LASTEXITCODE -ne 0) {
    Write-Host "[LOI] Khong the khoi dong Docker Database. Hay dam bao Docker Desktop dang chay!" -ForegroundColor Red
    exit 1
}

# Cho PostgreSQL san sang tren cong 5432
Write-Host "      Dang cho PostgreSQL san sang tren cong 5432..." -ForegroundColor DarkGray
$maxWait = 30
$ready = $false
for ($i = 0; $i -lt $maxWait; $i++) {
    docker exec glpo_postgres pg_isready -U glpo_admin -d glpo_db *> $null
    if ($LASTEXITCODE -eq 0) {
        $ready = $true
        break
    }
    Start-Sleep -Seconds 1
}
if (-not $ready) {
    Write-Host "[CANH BAO] PostgreSQL chua phan hoi pg_isready sau $maxWait giay, van tiep tuc..." -ForegroundColor Yellow
}
else {
    Write-Host "      -> PostgreSQL da san sang (localhost:5432)." -ForegroundColor Green
}

# 2. Mo cua so rieng cho Backend (Local Uvicorn)
Write-Host "[2/3] Dang khoi dong Backend FastAPI (Local - cong 8000)..." -ForegroundColor Yellow
$backendDir = Join-Path $RootDir "backend"
$backendCmd = @"
Set-Location '$backendDir'
`$env:DATABASE_URL = 'postgresql+asyncpg://glpo_admin:glpo_password@localhost:5432/glpo_db'
`$env:PYTHONPATH = '.;..'
Write-Host '=== BACKEND FASTAPI (http://localhost:8000) ===' -ForegroundColor Cyan
python -m uvicorn main:app --host 0.0.0.0 --port 8000
"@
Start-Process pwsh -ArgumentList "-NoExit", "-Command", $backendCmd

# 3. Mo cua so rieng cho Frontend (Local Vite)
Write-Host "[3/3] Dang khoi dong Frontend React/Vite (Local - cong 5173)..." -ForegroundColor Yellow
$frontendDir = Join-Path $RootDir "frontend"
$frontendCmd = @"
Set-Location '$frontendDir'
Write-Host '=== FRONTEND VITE (http://localhost:5173) ===' -ForegroundColor Green
npm run dev -- --host
"@
Start-Process pwsh -ArgumentList "-NoExit", "-Command", $frontendCmd

# Cho Backend (cong 8000) nap xong PyTorch va san sang
Write-Host "      Dang cho Backend san sang tren cong 8000 (nap PyTorch/OR-Tools)..." -ForegroundColor DarkGray
$backendReady = $false
for ($i = 0; $i -lt 45; $i++) {
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/docs" -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
        if ($resp.StatusCode -eq 200) {
            $backendReady = $true
            break
        }
    } catch { }
    Start-Sleep -Seconds 1
}
if ($backendReady) {
    Write-Host "      -> Backend da san sang (http://localhost:8000)." -ForegroundColor Green
} else {
    Write-Host "[CANH BAO] Backend van dang khoi dong, vui long doi them vai giay truoc khi tai trang." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Hoan tat! Cac dich vu dang chay:" -ForegroundColor Green
Write-Host "  - Database (Docker) : localhost:5432 (glpo_postgres)"
Write-Host "  - Backend  (Local)  : http://localhost:8000  (Docs: http://localhost:8000/docs)"
Write-Host "  - Frontend (Local)  : http://localhost:5173"
