@echo off
REM ============================================================================
REM  Pathway   : WARP3/GET_PICTURE_MODEL.bat
REM  Used by   : Andrew, once, to give the model house its picture model.
REM  Uses      : pip (diffusers, huggingface_hub, accelerate, peft,
REM              transformers - only those missing are installed),
REM              warp2/house/fetch_model.py.
REM  Description:
REM    Fetches Stable Diffusion 1.5 (stable-diffusion-v1-5/stable-diffusion-v1-5,
REM    licence CreativeML OpenRAIL-M) into hf_dl, only after its licence is
REM    read and found open; only the configs, tokenizer and half-size weights
REM    (about 2.6 GB). Where it came from is kept in warp2_source.json.
REM  User intention (Andrew, 2026-11-09 19:05): "holds models like ollama and
REM    comfy could inside the warp" - chosen: SD 1.5. (BUILD_LOG 1484.)
REM ============================================================================
setlocal
cd /d "%~dp0"
set "PYTHONPYCACHEPREFIX=%LOCALAPPDATA%\WARP3\pycache"
echo Making sure the libraries the house needs are here...
py -3.11 -m pip install diffusers huggingface_hub accelerate peft transformers
echo.
echo Fetching Stable Diffusion 1.5 (about 2.6 GB)...
py -3.11 -B -m warp2.house.fetch_model stable-diffusion-v1-5/stable-diffusion-v1-5 "%LOCALAPPDATA%\hf_dl\stable-diffusion-v1-5"
echo.
pause
endlocal
