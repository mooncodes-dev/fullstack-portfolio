@echo off
setlocal
cd /d "%~dp0"
set "HOST=127.0.0.1"
set "PORT=8796"
set "DB=stockpilot.db"
python backend\server.py --host %HOST% --port %PORT% --db %DB% %*
endlocal
