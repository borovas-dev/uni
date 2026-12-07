@echo off
REM Runs the tool through python.exe instead of the pip-generated c5.exe launcher,
REM which Windows Device Guard / App Control policies on managed (e.g. student) accounts block.
if not exist "%~dp0.venv\Scripts\python.exe" ( echo Not installed yet - run install.bat first. & exit /b 1 )
"%~dp0.venv\Scripts\python.exe" -m siaae_c5 %*
