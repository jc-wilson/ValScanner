@echo off
rem Runs the newest exe in dist\ in demo mode and saves screenshots to dev\exe_shots.
cd /d "%~dp0.."
if not exist dev mkdir dev
if exist dev\exe_check_done.txt del dev\exe_check_done.txt
for /f "delims=" %%f in ('dir /b /o-d dist\*.exe') do (
    set "EXE=%%f"
    goto run
)
echo No exe found in dist> dev\exe_check_done.txt
exit /b 1
:run
start "" /wait "dist\%EXE%" --demo --shots "%CD%\dev\exe_shots"
echo %EXE%> dev\exe_check_done.txt
