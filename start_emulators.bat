@echo off
REM Starts all 7 emulator windows: 5 spot sensors, the entry button and the gate relay.
REM Each one runs in its own (minimized) console, so its log is still visible.
cd /d "%~dp0"

for /L %%i in (1,1,5) do start "Spot %%i" /min py spot_sensor.py %%i
start "Entry Button" /min py entry_button.py
start "Gate Relay" /min py gate_relay.py
