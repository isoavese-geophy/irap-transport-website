@echo off
cd /d "%~dp0"
if not exist .venv py -m venv .venv || python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt || goto :fail
.venv\Scripts\python app.py
pause
exit /b
:fail
echo Could not install Flask. Check your internet connection and try again.
pause
