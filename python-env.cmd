@echo off
cd /d "%~dp0" || exit /b 1
set "KD_HOME="
if exist ".python-home" set /p KD_HOME=<".python-home"
if defined CONDA_PREFIX set "KD_HOME=%CONDA_PREFIX%"
if defined VIRTUAL_ENV set "KD_HOME=%VIRTUAL_ENV%\Scripts"
if exist ".venv\Scripts\python.exe" set "KD_HOME=%CD%\.venv\Scripts"
if not defined KD_HOME for %%F in (python.exe) do set "KD_HOME=%%~dp$PATH:F"
if not exist "%KD_HOME%\python.exe" (
    echo Python not found. See README.md for setup.
    pause
    exit /b 1
)
set "PATH=%KD_HOME%;%KD_HOME%\Library\bin;%KD_HOME%\Scripts;%PATH%"
set "QT_PLUGIN_PATH="
set "QT_QPA_PLATFORM_PLUGIN_PATH="
set "QT_QPA_PLATFORM=windows"
exit /b 0
