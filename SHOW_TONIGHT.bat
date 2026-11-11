@echo off
rem Prints, from this PC's own files, what Claude reported on 2026-11-10. Changes nothing.
cd /d "%~dp0"
python state\control\show_tonight.py
pause
