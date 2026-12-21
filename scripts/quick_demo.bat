@echo off
rem Launch the new Qt Quick UI with mock data. Never touches Riot Client.
cd /d "%~dp0.."
set PYTHONUNBUFFERED=1
if not exist dev mkdir dev
".venv\Scripts\python.exe" main_quick.py --demo %* > "dev\quick_demo_%RANDOM%.log" 2>&1
