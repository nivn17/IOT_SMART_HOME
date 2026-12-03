@echo off
REM Starts the whole system: 7 emulators, the Data Manager and the main GUI.
cd /d "%~dp0"

call start_emulators.bat
start "Manager" py manager.py
start "GUI" /min py gui.py
