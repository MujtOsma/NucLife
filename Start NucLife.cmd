@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Set up the Python environment using the README first.
    pause
    exit /b 1
)
echo. | ".venv\Scripts\python.exe" -m streamlit run app.py --server.headless false
if errorlevel 1 pause

