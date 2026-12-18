@echo off
rem WARP3/READ_MADE_LINES.bat - BUILD_LOG 2233. Reads the concept web's made lines (state\models\eye\save_keys.jsonl)
rem and labels each one: real-grew, real-rewired, real-shrank, harmless, harmless-suspect, unread. Reads only.
rem Optional: the first line number to show, e.g.  READ_MADE_LINES.bat 120
cd /d "%~dp0"
echo Reading the made lines of the concept web...
python projects\behemoth_eye\eye\made_line_reader.py state\models\eye\save_keys.jsonl %1
echo Done.
pause
