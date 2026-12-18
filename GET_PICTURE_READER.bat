@echo off
REM ============================================================================
REM  Pathway   : WARP3/GET_PICTURE_READER.bat
REM  Used by   : Andrew, once, to give the model house its picture reader.
REM  Uses      : pip (huggingface_hub, transformers - only when missing),
REM              warp2/house/fetch_model.py.
REM  Description:
REM    Fetches the house's picture reader (laion/CLIP-ViT-B-32-laion2B-s34B-b79K,
REM    licence MIT) into hf_dl, only after its licence is read and found open;
REM    only its configs, tokenizer and one weight file (about 600 MB). Where it
REM    came from is kept in warp2_source.json.
REM  User intention (Andrew, 2026-11-09 18:49): "use only internal models" -
REM    the WARP's own reader in place of Ollama's vision models.
REM    (BUILD_LOG 1485.)
REM ============================================================================
setlocal
cd /d "%~dp0"
set "PYTHONPYCACHEPREFIX=%LOCALAPPDATA%\WARP3\pycache"
py -3.11 -m pip install huggingface_hub transformers
echo.
echo Fetching the picture reader (about 600 MB)...
py -3.11 -B -m warp2.house.fetch_model laion/CLIP-ViT-B-32-laion2B-s34B-b79K "%LOCALAPPDATA%\hf_dl\CLIP-ViT-B-32-laion2B-s34B-b79K" *.json *.txt model.safetensors
echo.
pause
endlocal
