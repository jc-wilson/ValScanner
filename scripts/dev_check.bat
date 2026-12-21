@echo off
rem Runs the tests, then saves screenshots of every page of the new UI in demo mode.
rem Results: dev\tests.log, dev\shots.log, dev\shots\*.png
cd /d "%~dp0.."
set PYTHONUNBUFFERED=1
if not exist dev mkdir dev
if exist dev\check_done.txt del dev\check_done.txt
if exist dev\shots rmdir /s /q dev\shots
".venv\Scripts\python.exe" -m unittest discover -p "test_*.py" > dev\tests.log 2>&1
".venv\Scripts\python.exe" main_quick.py --demo --shots dev\shots > dev\shots.log 2>&1
echo done> dev\check_done.txt
