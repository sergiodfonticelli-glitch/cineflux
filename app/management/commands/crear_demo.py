"""
Crea (o actualiza) la cuenta de demostración pública.

Uso:
    python manage.py crear_demo
    python manage.py crear_demo --password "otra-clave"

El nombre de usuario sale de DEMO_USERNAME (por defecto "demo") y la contraseña de
DEMO_PASSWORD o del parámetro --password. La cuenta demo puede usar todo el sitio,
pero no puede cambiar su contraseña ni sus datos (ver es_cuenta_demo en views.py).
"""
import os

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from rest_framework.authtoken.models import Token

from app.models import PlataformaUsuario

# Algunas plataformas populares en Argentina (id de TMDB, nombre) para que "Mis plataformas" no arranque vacío
PLATAFORMAS_DEMO = [
    (8, 'Netflix'),
    (337, 'Disney Plus'),
    (119, 'Amazon Prime Video'),
]


class Command(BaseCommand):
    help = 'Crea o actualiza la cuenta de demostración pública.'

    def add_arguments(self, parser):
        parser.add_argument('--password', help='Contraseña de la cuenta demo (si no, usa DEMO_PASSWORD).')

    def handle(self, *args, **opciones):
        password = opciones.get('password') or os.environ.get('DEMO_PASSWORD') or 'cineflux-demo'
        usuario, creado = User.objects.get_or_create(
            username=settings.DEMO_USERNAME,
            defaults={'first_name': 'Usuario', 'last_name': 'Demo', 'email': 'demo@cineflux.local'},
        )
        usuario.is_staff = False
        usuario.is_superuser = False
        usuario.set_password(password)
        usuario.save()

        Token.objects.get_or_create(user=usuario)
        for provider_id, nombre in PLATAFORMAS_DEMO:
            PlataformaUsuario.objects.get_or_create(usuario=usuario, provider_id=provider_id, defaults={'nombre': nombre})

        accion = 'creada' if creado else 'actualizada'
        if opciones.get('verbosity', 1) > 0:
            self.stdout.write(self.style.SUCCESS(f'Cuenta demo {accion}: usuario "{usuario.username}".'))
