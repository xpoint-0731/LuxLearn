@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0" || exit /b 1

rem 优先复用项目环境，否则用 Python 启动器或 PATH 中的 Python。
set "PYTHON=.venv\Scripts\python.exe"
set "PY_ARGS="
if exist "%PYTHON%" "%PYTHON%" -c "pass" >nul 2>&1 && goto prepare
set "PYTHON=py.exe"
set "PY_ARGS=-3"
"%PYTHON%" %PY_ARGS% -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1 && goto prepare
set "PYTHON=python.exe"
set "PY_ARGS="
"%PYTHON%" -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1 && goto prepare
echo 启动失败：没找到 Python 3.11 或以上版本。请先安装 Python，再打开新的终端重试。
set "RESULT=1"
goto done

:prepare
"%PYTHON%" %PY_ARGS% -u start.py
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" goto done
if "%~1"=="--demo" (
    ".venv\Scripts\python.exe" -u demo.py %2
) else if "%~1"=="" (
    ".venv\Scripts\python.exe" -u main.py --open-browser
) else (
    ".venv\Scripts\python.exe" -u main.py %*
)
set "RESULT=%ERRORLEVEL%"

:done
if not "%RESULT%"=="0" pause
exit /b %RESULT%
