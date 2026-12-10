@echo off
cd /d "%~dp0"
del server.log server_err.log 2>nul
start /b "" python -u server.py > server.log 2>&1
