@echo off
rem ================================================================
rem  Start the MarkovLab graphical application on Windows.
rem  Double-click this file. It works from any location because it
rem  first moves to the folder that contains it. No Python path is
rem  written here: it uses uv if available, otherwise the "py"
rem  launcher, otherwise "python".
rem ================================================================
cd /d "%~dp0"

where uv >nul 2>nul
if %errorlevel% equ 0 (
    echo Starting MarkovLab with uv - the first start installs Matplotlib ...
    uv run main_gui.py %*
    goto finished
)

where py >nul 2>nul
if %errorlevel% equ 0 (
    py main_gui.py %*
    goto finished
)

python main_gui.py %*

:finished
rem Keep this window open if something went wrong, so the message can be read.
if errorlevel 1 pause
