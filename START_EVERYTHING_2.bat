@echo off
REM ============================================================================
REM  Pathway   : WARP2/START_EVERYTHING_2.bat
REM  Used by   : Andrew, once: puts everything in and starts the WARP.
REM  Uses      : state/control/commands/drop/al/apply.py (the room, the
REM              internal models and the model house put in place and tested;
REM              everything put back if anything new fails),
REM              GET_PICTURE_MODEL.bat (SD 1.5 for the house), WARP2.bat.
REM  Description:
REM    1. Puts in BUILD_LOG 1482 (the WARP adjusts to what it has), 1483 (only
REM       its own models), 1484 (the model house) and 1485 (the house reads
REM       pictures; the window's own fence), with their tests. If
REM       anything new fails, everything is put back and the WARP is NOT
REM       started.
REM    2. Fetches the house's picture model and its picture reader (each
REM       skipped when it is already there).
REM    3. Starts the WARP the usual way (WARP2.bat: the start gate, the window,
REM       ALL_STOP lifted, running continuously).
REM    What step 1 says is kept in state/control/commands/out/apply_al.txt.
REM  User intention (Andrew, 2026-11-09 19:39): "get the warp running and have
REM    it do it all".
REM ============================================================================
setlocal
cd /d "%~dp0"
set "PYTHONPYCACHEPREFIX=%LOCALAPPDATA%\WARP2\pycache"
echo [1/3] Putting in the room, the internal models and the model house, then testing them. This takes a while.
py -3.11 -B -u state\control\commands\drop\al\apply.py 2>&1 | py -3.11 -c "import sys; f = open(r'state\control\commands\out\apply_al.txt', 'w', encoding='utf-8'); [(sys.stdout.write(l), sys.stdout.flush(), f.write(l), f.flush()) for l in sys.stdin]"
if not exist "state\control\commands\out\apply_al.ok" (
    echo.
    echo Something new failed, so everything was put back and the WARP was not started.
    echo What happened is in state\control\commands\out\apply_al.txt
    pause
    exit /b 1
)
echo.
echo [2/3] The house's picture model and picture reader.
if exist "%LOCALAPPDATA%\hf_dl\stable-diffusion-v1-5\warp2_source.json" (
    echo Already here.
) else (
    py -3.11 -m pip install diffusers huggingface_hub accelerate peft transformers
    py -3.11 -B -m warp2.house.fetch_model stable-diffusion-v1-5/stable-diffusion-v1-5 "%LOCALAPPDATA%\hf_dl\stable-diffusion-v1-5"
)
if exist "%LOCALAPPDATA%\hf_dl\CLIP-ViT-B-32-laion2B-s34B-b79K\warp2_source.json" (
    echo The picture reader is already here.
) else (
    py -3.11 -B -m warp2.house.fetch_model laion/CLIP-ViT-B-32-laion2B-s34B-b79K "%LOCALAPPDATA%\hf_dl\CLIP-ViT-B-32-laion2B-s34B-b79K" *.json *.txt model.safetensors
)
echo.
echo [3/3] Starting the WARP.
call WARP2.bat
endlocal
