@echo off
if not exist "%~dp0.venv\Scripts\c5.exe" ( echo Not installed yet - run install.bat first. & exit /b 1 )
"%~dp0.venv\Scripts\c5.exe" %*
