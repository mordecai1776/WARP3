@echo off
REM ============================================================================
REM  Pathway   : WARP2/APPLY_ROOM_ADAPTS.bat
REM  Used by   : Andrew, once, while the WARP is stopped.
REM  Uses      : state/control/commands/drop/ri/apply.py (puts the files in
REM              place, runs their tests and the start gate, puts everything
REM              back if anything new fails, writes the build log).
REM  Description:
REM    Puts in the WARP adjusting to what it has (BUILD_LOG 1482) and only
REM    the WARP's own models, no Ollama (1483), while nothing is running. Does not start the WARP: ALL_STOP stays raised.
REM    Everything it says is also kept in
REM    state/control/commands/out/apply_ri.txt.
REM  User intention (Andrew, 2026-11-09 18:37): "if it doesn't have enough,
REM    it needs to adjust. If it has more, it needs to adjust to that ...
REM    adaptive all the way down to the hardware." 18:49: "we should not use
REM    ollama we need to use only internal models from this point."
REM ============================================================================
setlocal
cd /d "%~dp0"
set "PYTHONPYCACHEPREFIX=%LOCALAPPDATA%\WARP2\pycache"
echo Putting the adjusting room and the internal models in place, then testing them. This takes a while.
py -3.11 -B -u state\control\commands\drop\ri\apply.py 2>&1 | py -3.11 -c "import sys; f = open(r'state\control\commands\out\apply_ri.txt', 'w', encoding='utf-8'); [(sys.stdout.write(l), sys.stdout.flush(), f.write(l), f.flush()) for l in sys.stdin]"
echo.
echo Finished. The WARP is still stopped.
pause
endlocal
