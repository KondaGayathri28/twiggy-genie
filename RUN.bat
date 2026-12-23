@echo off
setlocal
cd /d "%~dp0"
title Twiggy Genie Launcher

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_project.ps1"
if errorlevel 1 (
    echo.
    echo [FAILED] Twiggy Genie encountered an error during startup.
    pause
    exit /b 1
)

echo.
pause
