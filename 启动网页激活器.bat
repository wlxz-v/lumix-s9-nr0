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
echo 正在启动本地网页激活器 http://127.0.0.1:8765/ ...
start "" http://127.0.0.1:8765/
%PY% "tools/web_server.py" --port 8765
pause
