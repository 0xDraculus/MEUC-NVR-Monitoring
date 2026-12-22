@echo off
setlocal
cd /d "%~dp0"
python -c "import sys;sys.exit(sys.version_info < (3,11))" || exit /b 1
python -m pip download --only-binary=:all: -r requirements.txt -d wheels || exit /b 1
python dev\assets.py || exit /b 1
echo Offline files verified. Copy the project with wheels and static. Exclude data, .env and .venv.
