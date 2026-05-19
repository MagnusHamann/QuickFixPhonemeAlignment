@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0LocalPhonemeAlignmentWorkflow.ps1"
echo.
pause

