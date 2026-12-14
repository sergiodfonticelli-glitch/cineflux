"""
Tests automáticos de CineFlux.

Se ejecutan con:   python manage.py test app
(o con doble clic en tests.bat)

Django crea una base de datos de prueba vacía, corre cada test y la borra al final:
los datos reales de db.sqlite3 no se tocan.

La API de TMDB se SIMULA (unittest.mock.patch): los tests no necesitan internet y
siempre reciben las mismas películas de ejemplo, así los resultados son predecibles.
"""
from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .formulario import FiltrosForm
from .models import Consulta, PeliculaGuardada, PlataformaUsuario, Resena
from .views import calcular_conveniencia

# ---------------------------------------------------------------------------
# TMDB simulado
# ---------------------------------------------------------------------------


def plataforma(id_plataforma, nombre):
    return {'provider_id': id_plataforma, 'provider_name': nombre, 'logo_path': f'/{id_plataforma}.jpg',
            'display_priority': id_plataforma, 'display_priorities': {'AR': id_plataforma}}


NETFLIX = plataforma(8, 'Netflix')
MAX = plataforma(1899, 'Max')
APPLE = plataforma(2, 'Apple TV')

# Película 1: en Netflix y Max · Película 2: solo en Max · Película 3: solo para alquilar
PELICULAS = {
    1: {'title': 'Película Uno', 'flatrate': [NETFLIX, MAX]},
    2: {'title': 'Película Dos', 'flatrate': [MAX]},
    3: {'title': 'Película Tres', 'rent': [APPLE]},
    4: {'title': 'Película en cines', 'estreno_ar': 'reciente'},
    5: {'title': 'Película que se estrena', 'estreno_ar': 'futuro'},
}


def resumen(id_pelicula, fecha='2020-05-01'):
    return {'id': id_pelicula, 'title': PELICULAS[id_pelicula]['title'],
            'original_title': PELICULAS[id_pelicula]['title'], 'release_date': fecha,
            'overview': 'Sinopsis de prueba', 'poster_path': '/poster.jpg', 'backdrop_path': None,
            'vote_average': 7.5}


def tmdb_falso(ruta, **parametros):
    """Reemplaza a tmdb.consultar(): devuelve datos fijos según la ruta pedida."""
    partes = ruta.split('/')
    if ruta.startswith('/movie/') and partes[2].isdigit():  # ficha de una película
        id_pelicula = int(partes[2])
        datos = resumen(id_pelicula)
        datos.update({
            'genres': [{'id': 18, 'name': 'Drama'}], 'runtime': 100, 'tagline': '', 'vote_count': 10,
            'credits': {'cast': [], 'crew': [{'job': 'Director', 'name': 'Directora de Prueba'}]},
            'videos': {'results': []},
            'watch/providers': {'results': {'AR': {
                'link': 'https://www.themoviedb.org/',
                'flatrate': PELICULAS[id_pelicula].get('flatrate', []),
                'rent': PELICULAS[id_pelicula].get('rent', []),
            }}},
            'recommendations': {'results': [resumen(2)]},
            'similar': {'results': []},
            'release_dates': {'results': []},
        })
        estreno = PELICULAS[id_pelicula].get('estreno_ar')
        if estreno:  # fecha de estreno en cines en Argentina (tipo 3)
            fecha = date.today() - timedelta(days=10) if estreno == 'reciente' else date.today() + timedelta(days=20)
            datos['release_dates'] = {'results': [{'iso_3166_1': 'AR', 'release_dates': [
                {'type': 3, 'release_date': fecha.isoformat() + 'T00:00:00.000Z'}]}]}
        return datos
    if ruta == '/watch/providers/movie':
        return {'results': [NETFLIX, MAX, APPLE]}
    if ruta == '/genre/movie/list':
        return {'genres': [{'id': 18, 'name': 'Drama'}]}
    if ruta == '/movie/upcoming':
        return {'results': [resumen(1, fecha='2030-01-01')]}
    # populares, búsqueda, catálogo, en cines
    return {'results': [resumen(1), resumen(2)], 'total_pages': 1}


class BaseTest(TestCase):
    CLAVE = 'Clave-Segura-2026'

    def setUp(self):
        simulador = patch('app.tmdb.consultar', side_effect=tmdb_falso)
        self.tmdb = simulador.start()
        self.addCleanup(simulador.stop)
        self.admin = User.objects.create_superuser('admin', 'admin@cineflux.com', self.CLAVE)
        self.ana = User.objects.create_user('ana', email='ana@mail.com', password=self.CLAVE)

    def entrar(self, usuario):
        self.client.login(username=usuario.username, password=self.CLAVE)


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------

class PaginasTests(BaseTest):

    def test_paginas_publicas_responden(self):
        for url in ['/', '/catalogo/', '/catalogo/?orden=puntaje&genero=18', '/buscar/?q=uno',
                    '/pelicula/1/', '/plataformas/', '/plataformas/8/', '/estrenos/', '/nosotros/',
                    '/contacto/', '/registrarse/', '/loguearse/']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_paginas_privadas_piden_login(self):
        for url in ['/mi_lista/', '/me_conviene/', '/mis_plataformas/', '/usuarios/', '/token/', '/cookies/']:
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(respuesta, f'/loguearse/?next={url}', fetch_redirect_response=False)

    def test_ficha_muestra_donde_ver_y_recomendadas(self):
        respuesta = self.client.get('/pelicula/1/')
        self.assertContains(respuesta, 'Dónde verla en Argentina')
        self.assertContains(respuesta, 'Netflix')
        self.assertContains(respuesta, 'Si te gustó esta')

    def test_ficha_de_pelicula_en_cines(self):
        respuesta = self.client.get('/pelicula/4/')
        self.assertContains(respuesta, 'En cines ahora')
        self.assertContains(respuesta, 'cinemark.com.ar')

    def test_ficha_de_pelicula_que_se_estrena(self):
        self.assertContains(self.client.get('/pelicula/5/'), 'Próximamente en cines')

    def test_ficha_sin_cines_ni_plataformas(self):
        self.assertNotContains(self.client.get('/pelicula/3/'), 'En cines ahora')

    def test_estrenos_muestra_fecha(self):
        self.assertContains(self.client.get('/estrenos/'), '01/01/2030')


# ---------------------------------------------------------------------------
# Registro, ingreso y salida (consignas 1 y 4)
# ---------------------------------------------------------------------------

class RegistroLoginTests(BaseTest):

    def registrar(self, username, clave1, clave2):
        return self.client.post('/registrarse/', {
            'username': username, 'password1': clave1, 'password2': clave2,
            'first_name': 'Nombre', 'last_name': 'Apellido', 'email': 'nuevo@mail.com',
        })

    def test_registro_crea_usuario_token_y_sesion(self):
        respuesta = self.registrar('nuevo', self.CLAVE, self.CLAVE)
        self.assertRedirects(respuesta, '/mis_plataformas/', fetch_redirect_response=False)
        usuario = User.objects.get(username='nuevo')
        self.assertTrue(Token.objects.filter(user=usuario).exists())
        self.assertEqual(int(self.client.session['_auth_user_id']), usuario.id)
        self.assertNotEqual(usuario.password, self.CLAVE)  # la contraseña se guarda cifrada

    def test_registro_contrasenas_distintas(self):
        respuesta = self.registrar('nuevo', self.CLAVE, 'Otra-Clave-2026')
        self.assertContains(respuesta, 'Las contraseñas no coinciden')
        self.assertFalse(User.objects.filter(username='nuevo').exists())

    def test_registro_usuario_repetido(self):
        respuesta = self.registrar('ana', self.CLAVE, self.CLAVE)
        self.assertContains(respuesta, 'El usuario ya existe')

    def test_registro_contrasena_debil(self):
        self.registrar('nuevo', '123', '123')
        self.assertFalse(User.objects.filter(username='nuevo').exists())

    def test_login_incorrecto_y_correcto(self):
        respuesta = self.client.post('/loguearse/', {'username': 'ana', 'password': 'mal'})
        self.assertContains(respuesta, 'Usuario o contraseña incorrectos')
        respuesta = self.client.post('/loguearse/', {'username': 'ana', 'password': self.CLAVE})
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)
        self.assertIn('_auth_user_id', self.client.session)

    def test_logout_cierra_la_sesion(self):
        self.entrar(self.ana)
        self.client.get('/cerrar_sesion/')
        self.assertNotIn('_auth_user_id', self.client.session)


class CambiarContrasenaTests(BaseTest):

    def cambiar(self, actual, nueva1, nueva2):
        return self.client.post('/cambiar_contrasena/', {
            'old_password': actual, 'new_password1': nueva1, 'new_password2': nueva2,
        })

    def test_cambio_correcto_y_sigue_logueado(self):
        self.entrar(self.ana)
        respuesta = self.cambiar(self.CLAVE, 'Nueva-Clave-2027', 'Nueva-Clave-2027')
        self.assertRedirects(respuesta, f'/usuarios/modificar/{self.ana.id}/', fetch_redirect_response=False)
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.check_password('Nueva-Clave-2027'))
        self.assertEqual(self.client.get('/mi_lista/').status_code, 200)  # la sesión sigue activa

    def test_contrasena_actual_incorrecta(self):
        self.entrar(self.ana)
        self.cambiar('incorrecta', 'Nueva-Clave-2027', 'Nueva-Clave-2027')
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.check_password(self.CLAVE))  # no cambió

    def test_nuevas_no_coinciden(self):
        self.entrar(self.ana)
        self.cambiar(self.CLAVE, 'Nueva-Clave-2027', 'Otra-Clave-2027')
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.check_password(self.CLAVE))

    def test_pide_login(self):
        respuesta = self.client.get('/cambiar_contrasena/')
        self.assertRedirects(respuesta, '/loguearse/?next=/cambiar_contrasena/', fetch_redirect_response=False)

# ---------------------------------------------------------------------------
# CRUD de usuarios (consigna 2)
# ---------------------------------------------------------------------------

class CrudUsuariosTests(BaseTest):

    def test_admin_crea_modifica_y_borra(self):
        self.entrar(self.admin)
        self.client.post('/usuarios/crear/', {'username': 'carlos', 'password1': self.CLAVE, 'password2': self.CLAVE})
        carlos = User.objects.get(username='carlos')

        self.client.post(f'/usuarios/modificar/{carlos.id}/', {'username': 'carlos', 'email': 'carlos@mail.com',
                                                               'is_active': 'on'})
        carlos.refresh_from_db()
        self.assertEqual(carlos.email, 'carlos@mail.com')

        self.client.post(f'/usuarios/borrar/{carlos.id}/')
        self.assertFalse(User.objects.filter(username='carlos').exists())

    def test_lista_de_usuarios_solo_para_admin(self):
        self.entrar(self.ana)
        self.assertRedirects(self.client.get('/usuarios/'), '/', fetch_redirect_response=False)
        self.assertNotContains(self.client.get('/'), '>Usuarios<')  # tampoco aparece en el menú
        self.entrar(self.admin)
        self.assertEqual(self.client.get('/usuarios/').status_code, 200)

    def test_usuario_comun_modifica_su_perfil(self):
        self.entrar(self.ana)
        respuesta = self.client.post(f'/usuarios/modificar/{self.ana.id}/', {'username': 'ana', 'email': 'nuevo@mail.com'})
        self.assertRedirects(respuesta, f'/usuarios/modificar/{self.ana.id}/', fetch_redirect_response=False)
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.email, 'nuevo@mail.com')

    def test_usuario_comun_no_puede_crear_ni_borrar(self):
        self.entrar(self.ana)
        self.client.post('/usuarios/crear/', {'username': 'carlos', 'password1': self.CLAVE, 'password2': self.CLAVE})
        self.assertFalse(User.objects.filter(username='carlos').exists())
        self.client.post(f'/usuarios/borrar/{self.admin.id}/')
        self.assertTrue(User.objects.filter(username='admin').exists())

    def test_usuario_comun_no_se_puede_dar_permisos_de_staff(self):
        self.entrar(self.ana)
        self.client.post(f'/usuarios/modificar/{self.ana.id}/', {'username': 'ana', 'is_staff': 'on'})
        self.ana.refresh_from_db()
        self.assertFalse(self.ana.is_staff)

    def test_admin_no_se_puede_borrar_a_si_mismo(self):
        self.entrar(self.admin)
        self.client.post(f'/usuarios/borrar/{self.admin.id}/')
        self.assertTrue(User.objects.filter(username='admin').exists())

    def test_buscador_de_usuarios(self):
        self.entrar(self.admin)
        respuesta = self.client.get('/usuarios/?q=ana@')
        self.assertContains(respuesta, 'ana@mail.com')
        self.assertNotContains(respuesta, 'admin@cineflux.com')


# ---------------------------------------------------------------------------
# API REST y Token (consigna 7)
# ---------------------------------------------------------------------------

class ApiTokenTests(BaseTest):

    def setUp(self):
        super().setUp()
        self.api = APIClient()
        self.token = Token.objects.create(user=self.ana)

    def con_token(self):
        self.api.credentials(HTTP_AUTHORIZATION='Token ' + self.token.key)

    def test_sin_token_responde_401(self):
        self.assertEqual(self.api.get('/api/mi-lista/').status_code, 401)

    def test_token_incorrecto_responde_401(self):
        self.api.credentials(HTTP_AUTHORIZATION='Token clave-falsa')
        self.assertEqual(self.api.get('/api/mi-lista/').status_code, 401)

    def test_crud_con_token(self):
        self.con_token()
        respuesta = self.api.post('/api/mi-lista/', {'tmdb_id': 1, 'titulo': 'Película Uno'})
        self.assertEqual(respuesta.status_code, 201)
        id_item = respuesta.json()['id']

        self.assertEqual(len(self.api.get('/api/mi-lista/').json()), 1)
        self.assertTrue(self.api.patch(f'/api/mi-lista/{id_item}/', {'vista': True}).json()['vista'])
        self.assertEqual(self.api.delete(f'/api/mi-lista/{id_item}/').status_code, 204)
        self.assertFalse(PeliculaGuardada.objects.exists())

    def test_no_se_puede_agregar_dos_veces(self):
        self.con_token()
        self.api.post('/api/mi-lista/', {'tmdb_id': 1, 'titulo': 'Película Uno'})
        self.assertEqual(self.api.post('/api/mi-lista/', {'tmdb_id': 1, 'titulo': 'Película Uno'}).status_code, 400)

    def test_cada_usuario_ve_solo_su_lista(self):
        ajena = PeliculaGuardada.objects.create(usuario=self.admin, tmdb_id=2, titulo='Película Dos')
        self.con_token()
        self.assertEqual(self.api.get('/api/mi-lista/').json(), [])
        self.assertEqual(self.api.get(f'/api/mi-lista/{ajena.id}/').status_code, 404)

    def test_obtener_token_con_usuario_y_clave(self):
        respuesta = self.api.post('/api/token/', {'username': 'ana', 'password': self.CLAVE})
        self.assertEqual(respuesta.json()['token'], self.token.key)


# ---------------------------------------------------------------------------
# Cookies y sesiones (consigna 8) y contacto (consigna 5)
# ---------------------------------------------------------------------------

class CookiesContactoTests(BaseTest):

    def test_cookies_para_usuarios_logueados(self):
        self.entrar(self.ana)
        respuesta = self.client.get('/cookies/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'Sesiones activas en el servidor')  # eso es solo para el staff
        self.entrar(self.admin)
        self.assertContains(self.client.get('/cookies/'), 'Sesiones activas en el servidor')

    def test_cookie_propia_y_contador_en_sesion(self):
        self.entrar(self.admin)
        self.client.get('/cookies/')
        respuesta = self.client.get('/cookies/')
        self.assertIn('ultima_visita', respuesta.cookies)
        self.assertEqual(self.client.session['visitas'], 2)

    def test_login_crea_cookie_sessionid(self):
        respuesta = self.client.post('/loguearse/', {'username': 'ana', 'password': self.CLAVE})
        self.assertIn('sessionid', respuesta.cookies)
        self.assertTrue(respuesta.cookies['sessionid']['httponly'])

    def test_contacto_guarda_la_consulta_con_el_usuario(self):
        self.entrar(self.ana)
        self.client.post('/contacto/', {'nombre': 'Ana', 'email': 'ana@mail.com', 'asunto': 'general',
                                        'mensaje': 'Hola'})
        consulta = Consulta.objects.get()
        self.assertEqual(consulta.usuario, self.ana)

    def test_contacto_rechaza_email_invalido(self):
        self.client.post('/contacto/', {'nombre': 'Ana', 'email': 'no-es-email', 'asunto': 'general',
                                        'mensaje': 'Hola'})
        self.assertFalse(Consulta.objects.exists())


# ---------------------------------------------------------------------------
# Reseñas
# ---------------------------------------------------------------------------

class ResenaTests(BaseTest):

    def test_crear_y_editar_resena(self):
        self.entrar(self.ana)
        self.client.post('/pelicula/1/resena/', {'puntaje': 4, 'comentario': 'Muy buena'})
        self.client.post('/pelicula/1/resena/', {'puntaje': 5, 'comentario': 'Excelente'})
        resena = Resena.objects.get()  # sigue habiendo UNA sola: se editó
        self.assertEqual(resena.puntaje, 5)
        self.assertEqual(resena.titulo_pelicula, 'Película Uno')

    def test_puntaje_invalido_no_se_guarda(self):
        self.entrar(self.ana)
        self.client.post('/pelicula/1/resena/', {'puntaje': 6})
        self.assertFalse(Resena.objects.exists())

    def test_promedio_en_la_ficha(self):
        Resena.objects.create(usuario=self.ana, tmdb_id=1, titulo_pelicula='Película Uno', puntaje=4)
        Resena.objects.create(usuario=self.admin, tmdb_id=1, titulo_pelicula='Película Uno', puntaje=5)
        self.assertContains(self.client.get('/pelicula/1/'), '4,5 / 5')

    def test_solo_el_autor_o_un_admin_puede_borrar(self):
        resena = Resena.objects.create(usuario=self.admin, tmdb_id=1, titulo_pelicula='Película Uno', puntaje=3)
        self.entrar(self.ana)
        self.client.post(f'/resena/{resena.id}/borrar/')
        self.assertTrue(Resena.objects.exists())
        self.entrar(self.admin)
        self.client.post(f'/resena/{resena.id}/borrar/')
        self.assertFalse(Resena.objects.exists())


# ---------------------------------------------------------------------------
# Mi lista, Mis plataformas y "¿Qué plataforma me conviene?"
# ---------------------------------------------------------------------------

class MiListaPlataformasTests(BaseTest):

    def test_agregar_y_quitar_de_mi_lista(self):
        self.entrar(self.ana)
        self.client.post('/pelicula/1/guardar/')
        self.assertTrue(PeliculaGuardada.objects.filter(usuario=self.ana, tmdb_id=1).exists())
        self.client.post('/pelicula/1/guardar/')
        self.assertFalse(PeliculaGuardada.objects.exists())

    def test_mis_plataformas_guarda_solo_ids_validos(self):
        self.entrar(self.ana)
        self.client.post('/mis_plataformas/', {'plataformas': ['8', '999', 'abc']})
        self.assertEqual(list(PlataformaUsuario.objects.values_list('provider_id', flat=True)), [8])

    def test_ficha_avisa_si_la_puede_ver(self):
        PlataformaUsuario.objects.create(usuario=self.ana, provider_id=8, nombre='Netflix')
        self.entrar(self.ana)
        self.assertContains(self.client.get('/pelicula/1/'), 'La podés ver con tus plataformas')

    def test_calculo_de_conveniencia(self):
        items = [PeliculaGuardada.objects.create(usuario=self.ana, tmdb_id=i, titulo=PELICULAS[i]['title'])
                 for i in (1, 2, 3)]
        resultado = calcular_conveniencia(items)
        ganadora = resultado['ranking'][0]
        self.assertEqual(ganadora['plataforma']['nombre'], 'Max')       # Max tiene la 1 y la 2
        self.assertEqual(len(ganadora['peliculas']), 2)
        self.assertEqual(resultado['sin_plataforma'], [items[2]])       # la 3 solo se alquila
        self.assertIsNone(resultado['combinacion'])                     # Netflix no suma nada nuevo

    def test_pagina_me_conviene(self):
        PeliculaGuardada.objects.create(usuario=self.ana, tmdb_id=2, titulo='Película Dos')
        self.entrar(self.ana)
        respuesta = self.client.get('/me_conviene/')
        self.assertContains(respuesta, 'Te conviene')
        self.assertContains(respuesta, 'Max')


# ---------------------------------------------------------------------------
# Catálogo con filtros
# ---------------------------------------------------------------------------

class FiltrosTests(BaseTest):

    def test_desde_mayor_que_hasta_es_invalido(self):
        form = FiltrosForm({'desde': 2020, 'hasta': 2000}, generos=[], plataformas=[])
        self.assertFalse(form.is_valid())

    def test_catalogo_traduce_filtros_a_parametros_de_tmdb(self):
        self.client.get('/catalogo/?orden=puntaje&genero=18&plataforma=8&desde=1990')
        llamada = [c for c in self.tmdb.call_args_list if c.args[0] == '/discover/movie'][-1]
        parametros = llamada.kwargs
        self.assertEqual(parametros['sort_by'], 'vote_average.desc')
        self.assertEqual(parametros['with_genres'], '18')
        self.assertEqual(parametros['with_watch_providers'], '8')
        self.assertEqual(parametros['primary_release_date.gte'], '1990-01-01')


class CuentaDemoTests(BaseTest):
    """La cuenta demo es pública: se puede usar, pero no cambiar su contraseña ni sus datos."""

    def setUp(self):
        super().setUp()
        from django.core.management import call_command
        call_command('crear_demo', password='clave-demo-123', verbosity=0)
        self.demo = User.objects.get(username='demo')

    def test_crear_demo_deja_la_cuenta_lista(self):
        self.assertFalse(self.demo.is_staff)
        self.assertTrue(self.demo.check_password('clave-demo-123'))
        self.assertTrue(Token.objects.filter(user=self.demo).exists())
        self.assertEqual(PlataformaUsuario.objects.filter(usuario=self.demo).count(), 3)

    def test_demo_puede_usar_el_sitio(self):
        self.client.force_login(self.demo)
        self.assertEqual(self.client.get('/mi_lista/').status_code, 200)

    def test_demo_no_puede_cambiar_su_contrasena(self):
        self.client.force_login(self.demo)
        respuesta = self.client.post('/cambiar_contrasena/', {
            'old_password': 'clave-demo-123', 'new_password1': 'OtraClave-2026!', 'new_password2': 'OtraClave-2026!'})
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)
        self.demo.refresh_from_db()
        self.assertTrue(self.demo.check_password('clave-demo-123'))

    def test_demo_no_puede_modificar_su_perfil(self):
        self.client.force_login(self.demo)
        respuesta = self.client.post(f'/usuarios/modificar/{self.demo.id}/', {'username': 'otro', 'email': 'x@x.com'})
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)
        self.demo.refresh_from_db()
        self.assertEqual(self.demo.username, 'demo')
