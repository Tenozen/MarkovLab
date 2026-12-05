@echo off
setlocal
rem ================================================================
rem  Start the MarkovLab graphical application on Windows.
rem  Double-click this file. It works from any location because it
rem  first moves to the folder that contains it. No Python path is
rem  written here: it uses uv if available, otherwise the "py"
rem  launcher, otherwise "python".
rem  Only Python itself has to be installed. If Matplotlib is
rem  missing, this file installs it first with pip (one time).
rem ================================================================
cd /d "%~dp0"

where uv >nul 2>nul
if %errorlevel% equ 0 (
    echo Starting MarkovLab with uv - the first start installs Matplotlib ...
    uv run main_gui.py %*
    goto finished
)

rem No uv: look for a working Python, first "py", then "python".
set "MARKOVLAB_PYTHON=py"
%MARKOVLAB_PYTHON% -c "import sys" >nul 2>nul
if %errorlevel% equ 0 goto have_python
set "MARKOVLAB_PYTHON=python"
%MARKOVLAB_PYTHON% -c "import sys" >nul 2>nul
if %errorlevel% equ 0 goto have_python

echo MarkovLab needs Python, but no Python was found on this computer.
echo Install Python 3.9 or newer from https://www.python.org/downloads/
echo and then double-click this file again.
pause
exit /b 1

:have_python
rem Matplotlib is the only library MarkovLab needs. Install it if missing.
%MARKOVLAB_PYTHON% -c "import matplotlib" >nul 2>nul
if %errorlevel% equ 0 goto run_app
echo Matplotlib is not installed yet. Installing it now, this is needed only once ...
%MARKOVLAB_PYTHON% -m pip install -r requirements.txt
if not %errorlevel% equ 0 echo Matplotlib could not be installed automatically. Check the internet connection.

:run_app
%MARKOVLAB_PYTHON% main_gui.py %*

:finished
rem Keep this window open if something went wrong, so the message can be read.
if errorlevel 1 pause
