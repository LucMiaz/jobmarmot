@echo off
rem Builds the application on this computer: dist\JobMarmot\JobMarmot.exe
rem Double-click this file. Needs Python 3.10 or newer.
setlocal
cd /d "%~dp0.."
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python introuvable. Installez Python depuis python.org ou le Microsoft Store.
  pause & exit /b 1
)
if not exist .venv %PY% -m venv .venv || (echo Echec de creation du venv & pause & exit /b 1)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
python -m pip install -e ".[build]" || (pause & exit /b 1)
pyinstaller --noconfirm packaging\jobmarmot.spec || (pause & exit /b 1)
python packaging\smoke_test.py "dist\JobMarmot" || (pause & exit /b 1)
echo.
echo Termine: "dist\JobMarmot\JobMarmot.exe"
echo Copiez le dossier "dist\JobMarmot" ou vous voulez, puis ouvrez l'application
echo et cliquez sur "Reglages", "Navigateur et extension..." puis "Relier le navigateur".
pause
