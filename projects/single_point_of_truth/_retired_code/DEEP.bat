@echo off
rem  Pathway: WARP/projects/SINGLE_POINT_OF_TRUTH/DEEP.bat
rem  ONE model, trained 100x longer than any sweep model, to reach the window
rem  where grokking is reported to occur (~10^5-10^6 steps). The sweep cannot
rem  get there: 90s per model stops around 10^4.
setlocal
cd /d "%~dp0"
set "PYTHONPYCACHEPREFIX=%LOCALAPPDATA%\BEHEMOTH_EYE\SPOT\pycache"
if exist "%PYTHONPYCACHEPREFIX%" rd /s /q "%PYTHONPYCACHEPREFIX%" 2>nul
py -3.11 -m spot.deep %*
pause
endlocal
