@echo off
setlocal
cd /d "%~dp0"
title Stopping Twiggy Genie

echo =====================================================
echo   Stopping Twiggy Genie Services...
echo =====================================================

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
  "$pidFile = Join-Path (Get-Location) 'data\run_pids.json';" ^
  "if (-not (Test-Path $pidFile)) { Write-Host 'No tracked Twiggy Genie PID file found (data\run_pids.json). Nothing to stop.'; exit 0 }" ^
  "$pids = Get-Content $pidFile -Raw | ConvertFrom-Json;" ^
  "foreach ($prop in $pids.PSObject.Properties) {" ^
  "  $name = $prop.Name; $procId = [int]$prop.Value;" ^
  "  if ($procId -gt 0) {" ^
  "    $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue;" ^
  "    if ($proc) {" ^
  "      Write-Host ('Stopping ' + $name + ' (PID ' + $procId + ' and child processes)...');" ^
  "      & taskkill /PID $procId /T /F | Out-Null;" ^
  "    } else {" ^
  "      Write-Host ($name + ' (PID ' + $procId + ') is already stopped.');" ^
  "    }" ^
  "  }" ^
  "}" ^
  "Remove-Item $pidFile -Force -ErrorAction SilentlyContinue;" ^
  "Write-Host 'All tracked Twiggy Genie processes stopped cleanly. Unrelated Python/Node apps were left untouched.'"

echo.
pause
