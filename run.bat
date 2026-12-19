@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
title 多電梯群控排程模擬器

set "VENV_DIR=%~dp0.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "REQ=%~dp0requirements.txt"
set "STAMP=%VENV_DIR%\.requirements.stamp"

echo ==================================================
echo   多電梯群控排程模擬器 - 環境檢查
echo ==================================================

rem ---------- 1. 檢查既有 venv 是否可用 ----------
if not exist "%VENV_PY%" goto create_venv
"%VENV_PY%" -c "import sys; assert sys.version_info >= (3, 8)" >nul 2>&1
if errorlevel 1 (
    echo [警告] 虛擬環境損毀或版本過舊，重新建立...
    rmdir /s /q "%VENV_DIR%"
    goto create_venv
)
echo [OK] 虛擬環境已存在：.venv
goto check_tk

rem ---------- 2. 建立 venv ----------
:create_venv
call :find_python
if not defined SYS_PY (
    echo [錯誤] 找不到 Python 3.8 以上版本。
    echo        請至 https://www.python.org/downloads/ 安裝，並勾選 "Add python.exe to PATH"。
    goto fail
)
echo [..] 使用 %SYS_PY% 建立虛擬環境 .venv ...
%SYS_PY% -m venv "%VENV_DIR%"
if errorlevel 1 (
    echo [錯誤] 建立虛擬環境失敗。
    goto fail
)
if exist "%STAMP%" del /q "%STAMP%"
echo [OK] 虛擬環境建立完成

rem ---------- 3. 檢查 tkinter ----------
:check_tk
"%VENV_PY%" -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo [錯誤] 此 Python 缺少 tkinter。請重新安裝 Python 並勾選 "tcl/tk and IDLE"。
    goto fail
)
echo [OK] tkinter 可用

rem ---------- 4. 依 requirements.txt 安裝套件（有變更才裝） ----------
if not exist "%REQ%" goto run_app
findstr /r /v /c:"^#" /c:"^ *$" "%REQ%" >nul 2>&1
if errorlevel 1 (
    echo [OK] 無需額外套件
    goto run_app
)
if exist "%STAMP%" (
    fc /b "%REQ%" "%STAMP%" >nul 2>&1
    if not errorlevel 1 (
        echo [OK] 套件已是最新
        goto run_app
    )
)
echo [..] 安裝套件 ...
"%VENV_PY%" -m pip install --disable-pip-version-check -r "%REQ%"
if errorlevel 1 (
    echo [錯誤] 套件安裝失敗。
    goto fail
)
copy /y "%REQ%" "%STAMP%" >nul
echo [OK] 套件安裝完成

rem ---------- 5. 啟動 ----------
:run_app
echo [..] 啟動模擬器 ...
"%VENV_PY%" "%~dp0main.py" %*
if errorlevel 1 (
    echo.
    echo [錯誤] 程式異常結束，請查看上方訊息。
    goto fail
)
endlocal
exit /b 0

:fail
echo.
pause
endlocal
exit /b 1

rem ---------- 子程序：尋找系統 Python ----------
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
