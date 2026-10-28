@echo off
setlocal
title quietOS menu
net session >nul 2>&1
if %errorlevel% neq 0 (
    if "%~1"=="" (
        powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    ) else (
        powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '%*' -Verb RunAs"
    )
    exit /b
)
mode con: cols=110 lines=50 >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0quietos.ps1" %*
if errorlevel 1 (
    echo.
    echo quietOS stopped with an error. See C:\ProgramData\quietOS\logs
    pause
)
