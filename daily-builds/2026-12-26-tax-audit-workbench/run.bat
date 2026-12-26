@echo off
rem LedgerGuard 실행 스크립트 (Windows)
rem 사용법: run.bat  (기본 http://127.0.0.1:8765)
setlocal
cd /d "%~dp0"

if "%LEDGERGUARD_HOST%"=="" set LEDGERGUARD_HOST=127.0.0.1
if "%LEDGERGUARD_PORT%"=="" set LEDGERGUARD_PORT=8765

where python >nul 2>nul
if errorlevel 1 (
  echo [오류] Python 3.10 이상이 설치되어 있지 않습니다.
  exit /b 1
)

python backend\server.py --host %LEDGERGUARD_HOST% --port %LEDGERGUARD_PORT% %*
endlocal
