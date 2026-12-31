@echo off
rem ChurnGuard v1.0.0 — 루프백(127.0.0.1) 전용 로컬 리텐션 콘솔 실행 스크립트
setlocal
cd /d "%~dp0"
if "%CHURNGUARD_HOST%"=="" set CHURNGUARD_HOST=127.0.0.1
if "%CHURNGUARD_PORT%"=="" set CHURNGUARD_PORT=8797
if "%CHURNGUARD_DB%"=="" set CHURNGUARD_DB=churnguard.db
where python3 >nul 2>nul && (set PY=python3) || (set PY=python)
%PY% backend\server.py --host %CHURNGUARD_HOST% --port %CHURNGUARD_PORT% --db %CHURNGUARD_DB% %*
endlocal
