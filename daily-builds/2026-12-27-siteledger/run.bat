@echo off
setlocal
cd /d "%~dp0"
if "%SITELEDGER_HOST%"=="" set SITELEDGER_HOST=127.0.0.1
if "%SITELEDGER_PORT%"=="" set SITELEDGER_PORT=8795
if "%SITELEDGER_DB%"=="" set SITELEDGER_DB=siteledger.db
python backend\server.py --host %SITELEDGER_HOST% --port %SITELEDGER_PORT% --db %SITELEDGER_DB% %*
