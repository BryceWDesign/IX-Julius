@echo off
cd /d "%~dp0"
python -B -m julius chat
if errorlevel 1 pause
