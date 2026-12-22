@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY=python"
py -3.13 -c "import sys" >nul 2>&1
if not errorlevel 1 set "PY=py -3.13"
%PY% -c "import sys; print(sys.version); sys.exit(sys.version_info < (3,11))"
if errorlevel 1 (
  echo Install Python 3.13 x64 for the bundled offline wheels. Minimum version is Python 3.11.
  goto error
)
%PY% -m venv .venv
if errorlevel 1 goto error
call ".venv\Scripts\activate.bat"
if errorlevel 1 goto error
if exist wheels\*.whl (
  python -m pip install --disable-pip-version-check --no-index --find-links=wheels -r requirements.txt
) else (
  python -m pip install --disable-pip-version-check -r requirements.txt
)
if errorlevel 1 goto error
python -m pip check
if errorlevel 1 goto error
python manage.py check
if errorlevel 1 goto error
echo Installation complete. Run start.bat
if not defined MEUC_UNATTENDED pause
exit /b 0
:error
echo Installation failed. Check the Python version, write access and wheel compatibility.
if not defined MEUC_UNATTENDED pause
exit /b 1
