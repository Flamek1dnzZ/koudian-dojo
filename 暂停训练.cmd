@echo off
setlocal
call "%~dp0python-env.cmd" || exit /b 1
"%KD_HOME%\python.exe" -X utf8 training.py --stop
if errorlevel 1 pause
