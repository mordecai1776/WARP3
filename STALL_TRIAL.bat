@echo off
REM WARP3/STALL_TRIAL.bat - a SYNTHETIC stall trial (BUILD_LOG 2456). It does not touch the running warp: it makes a
REM scratch journal and watcher beat go stale on purpose and writes what the warp's two readers say, with both clocks and
REM this machine's load, to state\diagnostics\stall_trials.jsonl.
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "PYTHONPATH=%CD%;%CD%\projects"
echo Running the synthetic stall trial (a few seconds)...
py -3.11 -u -B -m warp2.control.stall_trial "%CD%\state"
echo.
echo ALL DONE. The record is in state\diagnostics\stall_trials.jsonl. You can close this window now.
pause
