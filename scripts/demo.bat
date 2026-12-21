@echo off
rem Launch ValScanner with mock match data. Never touches Riot Client.
cd /d "%~dp0.."
set PYTHONPATH=%CD%
".venv\Scripts\python.exe" frontend\QApplication.py --demo %*
