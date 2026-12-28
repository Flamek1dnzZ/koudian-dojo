@echo off
setlocal
call "%~dp0python-env.cmd" || exit /b 1

"%KD_HOME%\python.exe" -X utf8 -m unittest -v || goto failed
"%KD_HOME%\python.exe" -X utf8 mac_preview.py --check --no-snapshots || goto failed
"%KD_HOME%\python.exe" -X utf8 studio_qt.py --self-test || goto failed
echo PASS
if "%~1"=="" pause
exit /b 0
:failed
echo FAIL
if "%~1"=="" pause
exit /b 1
