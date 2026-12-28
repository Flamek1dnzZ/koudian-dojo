@echo off
setlocal
call "%~dp0python-env.cmd" || exit /b 1
 "%KD_HOME%\python.exe" -X utf8 -c "import qt_api" || (
    echo Missing dependencies. See README.md for setup.
    pause
    exit /b 1
)
start "" "%KD_HOME%\pythonw.exe" -X utf8 mac_preview.py
if errorlevel 1 pause
