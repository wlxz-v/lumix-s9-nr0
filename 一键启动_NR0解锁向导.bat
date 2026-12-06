@echo off
chcp 65001 >nul
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
  where py >nul 2>nul && set "PY=py -3"
)
if not defined PY (
  echo [错误] 未找到 Python 3。请安装 https://www.python.org/downloads/ 并勾选 Add Python to PATH。
  pause
  exit /b 1
)
%PY% "tools/quick_nr0.py" %*
set "RC=%ERRORLEVEL%"
echo %* | findstr /C:"--self-check" >nul
if errorlevel 1 pause
exit /b %RC%
