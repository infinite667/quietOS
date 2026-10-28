@echo off
setlocal
title quietOS menu
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0quietos.ps1" %*
if errorlevel 1 (
    echo.
    echo quietOS stopped with an error. See C:\ProgramData\quietOS\logs
    pause
)
