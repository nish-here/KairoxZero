@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" training\share.py submit
pause