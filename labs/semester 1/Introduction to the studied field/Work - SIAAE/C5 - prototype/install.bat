@echo off
REM One-command installer for Windows:   install.bat
REM Creates a private virtual environment in .venv and installs the C5 prototype.
setlocal
cd /d "%~dp0"
set PY=
where py >nul 2>nul && (py -3 -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" && set PY=py -3)
if not defined PY (
  where python >nul 2>nul && (python -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" && set PY=python)
)
if not defined PY (
  echo ERROR: Python 3.10 or newer is required. Install it from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^).
  exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo ^>^> Creating virtual environment in .venv ...
  %PY% -m venv .venv || exit /b 1
)
echo ^>^> Installing C5 prototype and dependencies ...
.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
.venv\Scripts\python.exe -m pip install --quiet -e ".[dev]" || exit /b 1
echo.
echo Done. Try:
echo   c5 gui        - graphical interface in your browser
echo   c5            - interactive terminal menu
echo   c5 --help     - all commands
