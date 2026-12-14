@echo off
REM ============================================================
REM  CineFlux - corre los tests automaticos (no necesitan internet ni clave de TMDB)
REM ============================================================
cd /d "%~dp0"
call venv\Scripts\activate
python manage.py test app -v 2
pause
