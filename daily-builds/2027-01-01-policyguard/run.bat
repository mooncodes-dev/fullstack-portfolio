@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not defined POLICYGUARD_HOST set "POLICYGUARD_HOST=127.0.0.1"
if not defined POLICYGUARD_PORT set "POLICYGUARD_PORT=8798"
if not defined POLICYGUARD_DB set "POLICYGUARD_DB=policyguard.db"
python backend\server.py %*
exit /b %ERRORLEVEL%
