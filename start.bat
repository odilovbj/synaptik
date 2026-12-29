@echo off
rem Starts Synaptik on Windows. Double-click this file.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 scripts\start.py) || (python scripts\start.py)
if errorlevel 1 pause
