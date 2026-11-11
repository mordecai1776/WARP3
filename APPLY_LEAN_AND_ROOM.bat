@echo off
REM ============================================================================
REM  Pathway   : WARP2/APPLY_LEAN_AND_ROOM.bat
REM  Used by   : Andrew, once, while the WARP is stopped.
REM  Uses      : state/control/commands/drop/lr/apply.py (puts the files in
REM              place, runs their tests and the start gate, puts everything
REM              back if anything new fails, writes the build log).
REM  Description:
REM    Puts in the lean window (BUILD_LOG 1480) and the WARP's room (1481)
REM    while nothing is running. Does not start the WARP: ALL_STOP stays
REM    raised. Everything it says is also kept in
REM    state/control/commands/out/apply_lr.txt.
REM  User intention (Andrew, 2026-11-09 17:45): "close down the program until
REM    we get the ram use down to reasonable levels and get it to be adaptive
REM    to what it has access to."
REM ============================================================================
setlocal
cd /d "%~dp0"
set "PYTHONPYCACHEPREFIX=%LOCALAPPDATA%\WARP2\pycache"
echo Putting the lean window and the room in place, then testing them. This takes a while.
py -3.11 -B -u state\control\commands\drop\lr\apply.py 2>&1 | py -3.11 -c "import sys; f = open(r'state\control\commands\out\apply_lr.txt', 'w', encoding='utf-8'); [(sys.stdout.write(l), sys.stdout.flush(), f.write(l), f.flush()) for l in sys.stdin]"
echo.
echo Finished. The WARP is still stopped.
pause
endlocal
