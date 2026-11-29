@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1

rem 查找 Git Bash，避免误用 Windows 的 WSL bash.exe。
set "BASH_PATH=%ProgramFiles%\Git\bin\bash.exe"
if not exist "%BASH_PATH%" set "BASH_PATH=%LocalAppData%\Programs\Git\bin\bash.exe"
if not exist "%BASH_PATH%" if not "%ProgramFiles(x86)%"=="" set "BASH_PATH=%ProgramFiles(x86)%\Git\bin\bash.exe"
if not exist "%BASH_PATH%" for /f "delims=" %%G in ('where git.exe 2^>nul') do if exist "%%~dpG..\bin\bash.exe" set "BASH_PATH=%%~dpG..\bin\bash.exe"
if not exist "%BASH_PATH%" (
    echo 找不到 Git Bash。请先安装 Git for Windows，或在已有的 Git Bash 里运行 bash start.sh。
    pause
    exit /b 1
)

"%BASH_PATH%" start.sh %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" pause
exit /b %RESULT%
