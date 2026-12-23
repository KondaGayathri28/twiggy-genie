# Twiggy Genie - One-Click Startup Orchestrator (Windows PowerShell)
param(
    [switch]$NoBrowser,
    [switch]$UseDevServer
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "=====================================================" -ForegroundColor DarkYellow
Write-Host "   TWIGGY GENIE - One-Click Project Launcher" -ForegroundColor Yellow
Write-Host "   AI Food Ordering over Model Context Protocol (MCP)" -ForegroundColor Gray
Write-Host "=====================================================" -ForegroundColor DarkYellow
Write-Host ""

function Fail([string]$Message) {
    Write-Host ""
    Write-Host "[ERROR] $Message" -ForegroundColor Red
    Write-Host "Fix the issue above and double-click RUN.bat again." -ForegroundColor Yellow
    exit 1
}

function Test-PortInUse([int]$Port) {
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        return $null -ne $conn
    } catch {
        $net = netstat -ano | Select-String ":$Port\s+.*LISTENING"
        return $null -ne $net
    }
}

function Wait-HttpOk([string]$Url, [int]$TimeoutSeconds = 45, [string]$Label = "Service") {
    $elapsed = 0
    while ($elapsed -lt $TimeoutSeconds) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
                Write-Host "  [OK] $Label is ready at $Url" -ForegroundColor Green
                return $true
            }
        } catch {
            Start-Sleep -Seconds 1
            $elapsed += 1
        }
    }
    return $false
}

# STEP 1: Check Python
Write-Host "[STEP 1/14] Checking Python installation..." -ForegroundColor Cyan
$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCmd) {
    Fail "Python 3.10+ is not installed or not on PATH. Install Python from https://www.python.org/downloads/ and check 'Add Python to PATH'."
}
$PyVer = & python --version 2>&1
Write-Host "  Found $PyVer ($($PythonCmd.Source))" -ForegroundColor Green

# STEP 2: Check Node.js and npm (also detect portable local install if present)
Write-Host "[STEP 2/14] Checking Node.js and npm..." -ForegroundColor Cyan
$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
$NpmCmd = Get-Command npm -ErrorAction SilentlyContinue
$NodeBinDir = $null

if (-not $NodeCmd -or -not $NpmCmd) {
    $PortableRoot = Join-Path $env:LOCALAPPDATA "twiggy-node"
    if (Test-Path $PortableRoot) {
        $Candidate = Get-ChildItem -Path $PortableRoot -Directory -ErrorAction SilentlyContinue |
            Where-Object { Test-Path (Join-Path $_.FullName "node.exe") } |
            Select-Object -First 1
        if ($Candidate) {
            $NodeBinDir = $Candidate.FullName
            $env:PATH = "$NodeBinDir;$env:PATH"
            $NodeCmd = Get-Command node -ErrorAction SilentlyContinue
            $NpmCmd = Get-Command npm -ErrorAction SilentlyContinue
        }
    }
}

if (-not $NodeCmd -or -not $NpmCmd) {
    Fail "Node.js / npm is not installed. Install Node.js LTS from https://nodejs.org/ and re-run RUN.bat."
}
$NodeVer = & node --version 2>&1
$NpmVer = & npm.cmd --version 2>&1
Write-Host "  Found Node.js $NodeVer, npm $NpmVer" -ForegroundColor Green

# STEP 3: Check required project directories
Write-Host "[STEP 3/14] Verifying project directories..." -ForegroundColor Cyan
$RequiredDirs = @("backend", "backend\app", "frontend", "data", "docs")
foreach ($d in $RequiredDirs) {
    $full = Join-Path $ProjectRoot $d
    if (-not (Test-Path $full)) {
        if ($d -eq "data") {
            New-Item -ItemType Directory -Path $full -Force | Out-Null
        } else {
            Fail "Required project directory missing: $d"
        }
    }
}
Write-Host "  All required directories present." -ForegroundColor Green

# STEP 4: Create/validate Python virtual environment
Write-Host "[STEP 4/14] Preparing Python virtual environment..." -ForegroundColor Cyan
$VenvPython = $null
$LocalVenv = Join-Path $ProjectRoot ".venv"
$FallbackVenv = Join-Path $env:LOCALAPPDATA "twiggy-genie-venv"

function Test-PythonHealthy([string]$PyExe) {
    if (-not (Test-Path $PyExe)) { return $false }
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & $PyExe -c "import ctypes, sqlite3; print('OK')" 2>$null
        return ($LASTEXITCODE -eq 0 -and ($out -match "OK"))
    } catch {
        return $false
    } finally {
        $ErrorActionPreference = $prev
    }
}

$LocalPyExe = Join-Path $LocalVenv "Scripts\python.exe"
$FallbackPyExe = Join-Path $FallbackVenv "Scripts\python.exe"

if (Test-PythonHealthy $LocalPyExe) {
    $VenvPython = $LocalPyExe
    Write-Host "  Using existing project virtual environment: .venv" -ForegroundColor Green
} elseif (Test-PythonHealthy $FallbackPyExe) {
    $VenvPython = $FallbackPyExe
    Write-Host "  Using existing local virtual environment: $FallbackVenv" -ForegroundColor Green
} else {
    Write-Host "  Creating virtual environment..." -ForegroundColor Gray
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & python -m venv $LocalVenv *> $null
    $ErrorActionPreference = $prev
    if (Test-PythonHealthy $LocalPyExe) {
        $VenvPython = $LocalPyExe
        Write-Host "  Created virtual environment: .venv" -ForegroundColor Green
    } else {
        # Fallback for folders with Windows Low Mandatory Level ACLs where copied venv DLLs fail
        if (Test-Path $LocalVenv) { Remove-Item -Recurse -Force $LocalVenv -ErrorAction SilentlyContinue }
        Write-Host "  Local folder restricts venv DLL execution; creating venv in $FallbackVenv..." -ForegroundColor Yellow
        & python -m venv $FallbackVenv
        if (Test-PythonHealthy $FallbackPyExe) {
            $VenvPython = $FallbackPyExe
            Write-Host "  Created virtual environment: $FallbackVenv" -ForegroundColor Green
        } else {
            Fail "Failed to create a working Python virtual environment."
        }
    }
}

# STEP 5: Install missing Python dependencies
Write-Host "[STEP 5/14] Checking Python dependencies (requirements.txt)..." -ForegroundColor Cyan
$prev = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$DepsCheck = & $VenvPython -c "import fastapi, uvicorn, sqlalchemy, pydantic, jwt, bcrypt, httpx, httpx2, mcp, dotenv, email_validator, openpyxl; print('OK')" 2>$null
$depsExit = $LASTEXITCODE
$ErrorActionPreference = $prev
if ($depsExit -ne 0 -or -not ($DepsCheck -match "OK")) {
    Write-Host "  Installing missing Python packages from backend\requirements.txt..." -ForegroundColor Yellow
    & $VenvPython -m pip install --disable-pip-version-check -r (Join-Path $ProjectRoot "backend\requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        Fail "Failed to install Python dependencies from backend\requirements.txt."
    }
} else {
    Write-Host "  All Python dependencies already installed." -ForegroundColor Green
}

# STEP 6: Install missing frontend dependencies
Write-Host "[STEP 6/14] Checking frontend dependencies (node_modules)..." -ForegroundColor Cyan
$FrontendDir = Join-Path $ProjectRoot "frontend"
$NodeModules = Join-Path $FrontendDir "node_modules"
if (-not (Test-Path (Join-Path $NodeModules "next"))) {
    Write-Host "  Running npm install inside frontend\ ..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    & npm.cmd install
    $npmCode = $LASTEXITCODE
    Pop-Location
    if ($npmCode -ne 0) {
        Fail "npm install failed in frontend\. Check network connection and try again."
    }
} else {
    Write-Host "  Frontend dependencies already installed." -ForegroundColor Green
}

# STEP 7: Check backend/.env and AI API key configuration
Write-Host "[STEP 7/14] Checking backend\.env and AI API key configuration..." -ForegroundColor Cyan
$BackendEnvFile = Join-Path $ProjectRoot "backend\.env"
$BackendEnvExample = Join-Path $ProjectRoot "backend\.env.example"
if (-not (Test-Path $BackendEnvFile) -and (Test-Path $BackendEnvExample)) {
    Copy-Item $BackendEnvExample $BackendEnvFile
    Write-Host "  Created backend\.env from backend\.env.example (add GEMINI_API_KEY there)." -ForegroundColor Yellow
}
$HasGemini = $false
$HasOpenAI = $false
if (Test-Path $BackendEnvFile) {
    $envText = Get-Content $BackendEnvFile -Raw
    if ($envText -match "(?m)^GEMINI_API_KEY=\S+") { $HasGemini = $true }
    if ($envText -match "(?m)^OPENAI_API_KEY=\S+") { $HasOpenAI = $true }
}
if ($HasGemini) {
    Write-Host "  [OK] GEMINI_API_KEY detected in backend\.env (Genie AI live mode enabled)." -ForegroundColor Green
} elseif ($HasOpenAI) {
    Write-Host "  [OK] OPENAI_API_KEY detected in backend\.env (Genie AI live mode enabled)." -ForegroundColor Green
} else {
    Write-Host "  [INFO] No GEMINI_API_KEY configured in backend\.env yet." -ForegroundColor Yellow
    Write-Host "         Ordinary ordering, cart, preview, tracking, and MCP tools work fully." -ForegroundColor Gray
    Write-Host "         Add GEMINI_API_KEY=<your-key> to backend\.env to enable Genie AI chat." -ForegroundColor Gray
}

# STEP 8: Initialize SQLite database
Write-Host "[STEP 8/14] Initializing SQLite database..." -ForegroundColor Cyan
$BackendDir = Join-Path $ProjectRoot "backend"
Push-Location $BackendDir
& $VenvPython -c "from app.database import init_db; init_db(); print('DB initialized')"
$dbCode = $LASTEXITCODE
Pop-Location
if ($dbCode -ne 0) {
    Fail "Database initialization failed."
}

# STEP 9: Import original competition dataset if not yet imported
Write-Host "[STEP 9/14] Checking competition dataset import..." -ForegroundColor Cyan
& $VenvPython (Join-Path $ProjectRoot "backend\app\scripts\import_dataset.py")
if ($LASTEXITCODE -ne 0) {
    Fail "Failed to import the original competition dataset. Ensure restaurants.json and dishes.json exist in the workspace."
}

# Port & duplicate instance check
$PidFile = Join-Path $ProjectRoot "data\run_pids.json"
$BackendPort = 8000
$McpPort = 8001
$FrontendPort = 3000

$BackendRunning = Wait-HttpOk -Url "http://127.0.0.1:$BackendPort/health" -TimeoutSeconds 2 -Label "Backend (existing)"
$McpRunning = Wait-HttpOk -Url "http://127.0.0.1:$McpPort/health" -TimeoutSeconds 2 -Label "MCP Server (existing)"
$FrontendRunning = Wait-HttpOk -Url "http://127.0.0.1:$FrontendPort" -TimeoutSeconds 2 -Label "Frontend (existing)"

$TrackedPids = @{}
if (Test-Path $PidFile) {
    try {
        $old = Get-Content $PidFile -Raw | ConvertFrom-Json
        foreach ($prop in $old.PSObject.Properties) {
            $TrackedPids[$prop.Name] = $prop.Value
        }
    } catch {}
}

# STEP 10: Start FastAPI backend
Write-Host "[STEP 10/14] Starting FastAPI Backend on http://localhost:$BackendPort ..." -ForegroundColor Cyan
if ($BackendRunning) {
    Write-Host "  Backend is already running on port $BackendPort (skipping duplicate start)." -ForegroundColor Yellow
} elseif (Test-PortInUse $BackendPort) {
    Fail "Port $BackendPort is already occupied by another process. Run STOP.bat or free port $BackendPort."
} else {
    $beCmd = "cd /d `"$BackendDir`" && title Twiggy Genie - Backend (8000) && `"$VenvPython`" -m uvicorn app.main:app --host 127.0.0.1 --port $BackendPort"
    $beProc = Start-Process -FilePath "cmd.exe" -ArgumentList "/k", $beCmd -PassThru -WindowStyle Minimized
    $TrackedPids["backend"] = $beProc.Id
    Write-Host "  Started FastAPI Backend (PID $($beProc.Id))." -ForegroundColor Green
}

# STEP 11: Start MCP server
Write-Host "[STEP 11/14] Starting MCP Server on http://localhost:$McpPort/mcp ..." -ForegroundColor Cyan
if ($McpRunning) {
    Write-Host "  MCP Server is already running on port $McpPort (skipping duplicate start)." -ForegroundColor Yellow
} elseif (Test-PortInUse $McpPort) {
    Fail "Port $McpPort is already occupied by another process. Run STOP.bat or free port $McpPort."
} else {
    $mcpCmd = "cd /d `"$BackendDir`" && title Twiggy Genie - MCP Server (8001) && `"$VenvPython`" -m app.mcp_server"
    $mcpProc = Start-Process -FilePath "cmd.exe" -ArgumentList "/k", $mcpCmd -PassThru -WindowStyle Minimized
    $TrackedPids["mcp"] = $mcpProc.Id
    Write-Host "  Started MCP Server (PID $($mcpProc.Id))." -ForegroundColor Green
}

# STEP 12: Start Next.js frontend
Write-Host "[STEP 12/14] Starting Next.js Frontend on http://localhost:$FrontendPort ..." -ForegroundColor Cyan
if ($FrontendRunning) {
    Write-Host "  Frontend is already running on port $FrontendPort (skipping duplicate start)." -ForegroundColor Yellow
} elseif (Test-PortInUse $FrontendPort) {
    Fail "Port $FrontendPort is already occupied by another process. Run STOP.bat or free port $FrontendPort."
} else {
    $pathPrefix = if ($NodeBinDir) { "set `"PATH=$NodeBinDir;%PATH%`" && " } else { "" }
    $hasBuild = Test-Path (Join-Path $FrontendDir ".next\BUILD_ID")
    $nextMode = if ($hasBuild -and -not $UseDevServer) { "start" } else { "dev" }
    $feCmd = "${pathPrefix}cd /d `"$FrontendDir`" && title Twiggy Genie - Frontend (3000) && npm.cmd run $nextMode"
    $feProc = Start-Process -FilePath "cmd.exe" -ArgumentList "/k", $feCmd -PassThru -WindowStyle Minimized
    $TrackedPids["frontend"] = $feProc.Id
    Write-Host "  Started Next.js Frontend ($nextMode mode, PID $($feProc.Id))." -ForegroundColor Green
}

$TrackedPids | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

# STEP 13: Wait for all services to pass health checks
Write-Host "[STEP 13/14] Waiting for all services to become healthy..." -ForegroundColor Cyan
$okBe = Wait-HttpOk -Url "http://127.0.0.1:$BackendPort/health" -TimeoutSeconds 45 -Label "FastAPI Backend"
if (-not $okBe) { Fail "FastAPI Backend did not become healthy at http://127.0.0.1:$BackendPort/health" }

$okMcp = Wait-HttpOk -Url "http://127.0.0.1:$McpPort/health" -TimeoutSeconds 45 -Label "MCP Server"
if (-not $okMcp) { Fail "MCP Server did not become healthy at http://127.0.0.1:$McpPort/health" }

$okFe = Wait-HttpOk -Url "http://127.0.0.1:$FrontendPort" -TimeoutSeconds 90 -Label "Next.js Frontend"
if (-not $okFe) { Fail "Next.js Frontend did not become ready at http://127.0.0.1:$FrontendPort" }

# STEP 14: Open browser
Write-Host "[STEP 14/14] Opening Twiggy Genie in default browser..." -ForegroundColor Cyan
if (-not $NoBrowser) {
    Start-Process "http://localhost:$FrontendPort"
}

Write-Host ""
Write-Host "=====================================================" -ForegroundColor Green
Write-Host "   TWIGGY GENIE IS RUNNING!" -ForegroundColor Green
Write-Host "   Frontend:      http://localhost:$FrontendPort" -ForegroundColor White
Write-Host "   Backend API:   http://localhost:$BackendPort" -ForegroundColor White
Write-Host "   API Docs:      http://localhost:$BackendPort/docs" -ForegroundColor White
Write-Host "   MCP Endpoint:  http://localhost:$McpPort/mcp" -ForegroundColor White
Write-Host "   To stop all services cleanly, double-click STOP.bat" -ForegroundColor Yellow
Write-Host "=====================================================" -ForegroundColor Green
