@echo off
rem Starts the application from the sources, without building it.
setlocal
cd /d "%~dp0.."
if not exist .venv (
  py -3 -m venv .venv || (pause & exit /b 1)
  .venv\Scripts\python.exe -m pip install -e ".[all]" || (pause & exit /b 1)
)
start "" .venv\Scripts\pythonw.exe -m jobmarmot
