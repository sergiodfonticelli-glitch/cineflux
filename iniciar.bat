@echo off
REM Inicia el servidor de CineFlux en http://127.0.0.1:8000/
cd /d "%~dp0"
call venv\Scripts\activate
python manage.py runserver
