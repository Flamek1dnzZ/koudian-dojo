@echo off
setlocal
call "%~dp0python-env.cmd" || exit /b 1
 "%KD_HOME%\python.exe" -X utf8 -c "import tkinter, PIL.ImageTk, PyQt6.QtSvg" || (
    echo Missing dependencies. See README.md for setup.
    pause
    exit /b 1
)
start "" "%KD_HOME%\pythonw.exe" -X utf8 mac_preview.py
if errorlevel 1 pause
