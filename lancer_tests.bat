@echo off
rem Lance tous les essais. Ils utilisent des dossiers temporaires : vos donnees ne sont pas touchees.
cd /d "%~dp0"
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% -m pytest tests -q
pause
