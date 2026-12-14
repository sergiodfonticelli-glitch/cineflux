"""
Configuración del proyecto CineFlux.
"""
import os
import sys
from pathlib import Path

from django.contrib.messages import constants as messages

BASE_DIR = Path(__file__).resolve().parent.parent


def cargar_env(ruta):
    """Lee un archivo .env (CLAVE=valor por línea) y carga las variables que no estén definidas.
    Así los datos secretos (claves) quedan fuera del código y del repositorio."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding='utf-8').splitlines():
        linea = linea.strip()
        if not linea or linea.startswith('#') or '=' not in linea:
            continue
        clave, valor = linea.split('=', 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


cargar_env(BASE_DIR / '.env')

# DEBUG=1 solo en desarrollo: muestra el detalle de los errores.
DEBUG = os.environ.get('DJANGO_DEBUG', '0') == '1'

# La clave secreta va en el .env. En desarrollo hay una de respaldo; en producción es obligatoria.
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    if not DEBUG and 'test' not in sys.argv:
        raise RuntimeError('Falta DJANGO_SECRET_KEY en el archivo .env (ver .env.example).')
    SECRET_KEY = 'django-insecure-solo-para-desarrollo-local'

ALLOWED_HOSTS = [h.strip() for h in os.environ.get('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost').split(',') if h.strip()]


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'app',
    'rest_framework',
    'rest_framework.authtoken',  # tabla de Tokens de usuarios
    'crispy_forms',
    'crispy_bootstrap5',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'cineflux.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,  # busca las plantillas en app/templates
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'cineflux.wsgi.application'


# Base de datos (SQLite: un archivo db.sqlite3 en la carpeta del proyecto)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Idioma y zona horaria de Argentina
LANGUAGE_CODE = 'es-ar'
TIME_ZONE = 'America/Argentina/Buenos_Aires'
USE_I18N = True
USE_TZ = True

# Archivos estáticos (CSS, imágenes del sitio) -> app/static
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'  # donde collectstatic junta los estilos al publicarla

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Login: a dónde mandar al usuario si entra a una página protegida sin sesión
LOGIN_URL = 'loguearse'

# Sesiones y cookies
SESSION_COOKIE_AGE = 60 * 60 * 24  # la sesión dura 1 día (en segundos)
SESSION_SAVE_EVERY_REQUEST = True  # cada visita renueva el vencimiento
SESSION_COOKIE_HTTPONLY = True     # JavaScript no puede leer la cookie sessionid

# Django REST Framework: acepta Token (Postman, curl, etc.) o sesión (navegador).
# Token va primero para que, sin credenciales, la API responda 401 (no autenticado).
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
}

# API de TMDB (The Movie Database). Se pide gratis en https://www.themoviedb.org/settings/api
# y se guarda en el .env como TMDB_API_KEY.
TMDB_API_KEY = os.environ.get('TMDB_API_KEY', '')

# Cuenta de demostración pública: se puede usar pero no modificar (ver crear_demo).
DEMO_USERNAME = os.environ.get('DEMO_USERNAME', 'demo')

# Crispy forms con Bootstrap 5 (visto en clase)
CRISPY_ALLOWED_TEMPLATE_PACKS = 'bootstrap5'
CRISPY_TEMPLATE_PACK = 'bootstrap5'

# Para que los mensajes de error se vean rojos en Bootstrap
MESSAGE_TAGS = {
    messages.ERROR: 'danger',
}

# Seguridad extra cuando el sitio está publicado (HTTPS)
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
