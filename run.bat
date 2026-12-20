@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
title Elevator group control simulator

set "VENV_DIR=%~dp0.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "REQ=%~dp0requirements.txt"
set "STAMP=%VENV_DIR%\.requirements.stamp"

echo ==================================================
echo   Elevator group control simulator - environment check
echo ==================================================

rem ---------- 1. check that an existing venv works ----------
if not exist "%VENV_PY%" goto create_venv
"%VENV_PY%" -c "import sys; assert sys.version_info >= (3, 8)" >nul 2>&1
if errorlevel 1 (
    echo [warning] The virtual environment is broken or too old; recreating it...
    rmdir /s /q "%VENV_DIR%"
    goto create_venv
)
echo [OK] Virtual environment found: .venv
goto check_tk

rem ---------- 2. create the venv ----------
:create_venv
call :find_python
if not defined SYS_PY (
    echo [error] Python 3.8 or newer not found.
    echo         Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
    goto fail
)
echo [..] Creating the virtual environment .venv with %SYS_PY% ...
%SYS_PY% -m venv "%VENV_DIR%"
if errorlevel 1 (
    echo [error] Could not create the virtual environment.
    goto fail
)
if exist "%STAMP%" del /q "%STAMP%"
echo [OK] Virtual environment created

rem ---------- 3. check tkinter ----------
:check_tk
"%VENV_PY%" -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo [error] This Python has no tkinter. Reinstall Python and tick "tcl/tk and IDLE".
    goto fail
)
echo [OK] tkinter available

rem ---------- 4. install requirements.txt (only when it changed) ----------
if not exist "%REQ%" goto run_app
findstr /r /v /c:"^#" /c:"^ *$" "%REQ%" >nul 2>&1
if errorlevel 1 (
    echo [OK] No extra packages needed
    goto run_app
)
if exist "%STAMP%" (
    fc /b "%REQ%" "%STAMP%" >nul 2>&1
    if not errorlevel 1 (
        echo [OK] Packages up to date
        goto run_app
    )
)
echo [..] Installing packages ...
"%VENV_PY%" -m pip install --disable-pip-version-check -r "%REQ%"
if errorlevel 1 (
    echo [error] Package installation failed.
    goto fail
)
copy /y "%REQ%" "%STAMP%" >nul
echo [OK] Packages installed

rem ---------- 5. start ----------
:run_app
echo [..] Starting the simulator ...
"%VENV_PY%" "%~dp0main.py" %*
if errorlevel 1 (
    echo.
    echo [error] The program ended with an error; see the messages above.
    goto fail
)
endlocal
exit /b 0

:fail
echo.
pause
endlocal
exit /b 1

rem ---------- subroutine: find the system Python ----------
:find_python
set "SYS_PY="
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -c "import sys; assert sys.version_info >= (3, 8)" >nul 2>&1
    if not errorlevel 1 (
        set "SYS_PY=py -3"
        goto :eof
    )
)
where python >nul 2>&1
if not errorlevel 1 (
    python -c "import sys; assert sys.version_info >= (3, 8)" >nul 2>&1
    if not errorlevel 1 set "SYS_PY=python"
)
goto :eof
