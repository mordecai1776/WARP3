@echo off
REM Intention (Claude, 2026-11-05): put back what the start gate set aside after cp1; see state\diagnostics\restore_after_cp1.txt
cd /d "%~dp0"
"C:\Users\morde\AppData\Local\Programs\Python\Python311\python.exe" -B "state\control\commands\drop\fx\cp\restore_tree.py"
