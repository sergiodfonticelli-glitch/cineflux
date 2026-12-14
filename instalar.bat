@echo off
REM ============================================================
REM  CineFlux - instalación en Windows (doble clic o desde la terminal)
REM  Requiere Python 3.10 o superior: https://www.python.org/downloads/
REM ============================================================
cd /d "%~dp0"

echo [1/5] Creando el entorno virtual (venv)...
if not exist venv (
    py -m venv venv
)

echo [2/5] Instalando Django, DRF y demas librerias...
call venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt

echo [3/5] Preparando el archivo de configuracion .env...
if not exist .env (
    copy .env.example .env >nul
    echo     Se creo .env: abrilo y completa TMDB_API_KEY con tu clave de TMDB.
)

echo [4/5] Creando las tablas de la base de datos y la cuenta demo...
python manage.py migrate
python manage.py crear_demo

echo [5/5] Listo.
echo   - Completa TMDB_API_KEY en el archivo .env (si todavia no lo hiciste).
echo   - Para crear un administrador: python manage.py createsuperuser
echo   - Para iniciar el sitio: iniciar.bat y entra a http://127.0.0.1:8000/
pause
