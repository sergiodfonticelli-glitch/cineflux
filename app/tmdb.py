"""
Conexión con la API de TMDB (The Movie Database): https://developer.themoviedb.org

Todas las consultas a TMDB pasan por la función consultar(). Las respuestas se
guardan 1 hora en la caché de Django para no pedir lo mismo muchas veces.

Los datos de "dónde ver" (plataformas) los provee JustWatch a través de TMDB,
por eso el sitio muestra la atribución a JustWatch.
"""
from datetime import date
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.core.cache import cache

URL_BASE = 'https://api.themoviedb.org/3'
URL_IMAGENES = 'https://image.tmdb.org/t/p/'
REGION = 'AR'          # país para "dónde ver"
IDIOMA = 'es-AR'       # idioma de títulos y sinopsis
MAX_PAGINAS = 500      # TMDB no devuelve más de 500 páginas


class ErrorTMDB(Exception):
    """Error al consultar TMDB, con un mensaje listo para mostrar al usuario."""


def consultar(ruta, **parametros):
    parametros.setdefault('language', IDIOMA)
    clave_cache = 'tmdb:' + ruta + '?' + urlencode(sorted(parametros.items()))

    datos = cache.get(clave_cache)
    if datos is not None:
        return datos

    if not settings.TMDB_API_KEY:
        raise ErrorTMDB('Falta la clave de TMDB. Agregá TMDB_API_KEY en el archivo .env (ver .env.example).')
    parametros['api_key'] = settings.TMDB_API_KEY
    try:
        respuesta = requests.get(URL_BASE + ruta, params=parametros, timeout=10)
    except requests.exceptions.RequestException:
        raise ErrorTMDB('No pudimos conectarnos con TMDB. Revisá tu conexión a internet.')

    if respuesta.status_code == 401:
        raise ErrorTMDB('La clave de TMDB no es válida. Revisá TMDB_API_KEY en el archivo .env.')
    if respuesta.status_code == 404:
        raise ErrorTMDB('No encontramos esa película en TMDB.')
    if not respuesta.ok:
        raise ErrorTMDB(f'TMDB respondió con un error ({respuesta.status_code}). Probá de nuevo en un rato.')

    datos = respuesta.json()
    cache.set(clave_cache, datos, 60 * 60)
    return datos


# ---------------------------------------------------------------------------
# Funciones para dar formato a los datos
# ---------------------------------------------------------------------------

def imagen(ruta, tamanio='w342'):
    """TMDB devuelve '/abc.jpg'; le agregamos la dirección completa."""
    if not ruta:
        return ''
    return f'{URL_IMAGENES}{tamanio}{ruta}'


def preparar_pelicula(p):
    """Pasa una película de TMDB (en inglés) a un diccionario en castellano."""
    fecha = p.get('release_date') or ''
    return {
        'id': p.get('id'),
        'titulo': p.get('title') or p.get('original_title') or 'Sin título',
        'titulo_original': p.get('original_title', ''),
        'anio': fecha[:4],
        'resumen': p.get('overview', ''),
        'poster': imagen(p.get('poster_path')),
        'fondo': imagen(p.get('backdrop_path'), 'w1280'),
        'puntaje': round(p.get('vote_average') or 0, 1),
    }


def preparar_lista(datos):
    """Para las respuestas con muchas películas (populares, búsqueda, por plataforma)."""
    peliculas = [preparar_pelicula(p) for p in datos.get('results', [])]
    total_paginas = min(datos.get('total_pages') or 1, MAX_PAGINAS)
    return peliculas, total_paginas


def preparar_plataforma(p):
    return {
        'id': p.get('provider_id'),
        'nombre': p.get('provider_name', ''),
        'logo': imagen(p.get('logo_path'), 'w92'),
    }


# ---------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------

def populares(pagina=1):
    return preparar_lista(consultar('/movie/popular', region=REGION, page=pagina))


def buscar(texto, pagina=1):
    return preparar_lista(consultar('/search/movie', query=texto, page=pagina, include_adult='false'))


# Opciones de orden: clave del formulario -> parámetro sort_by de TMDB
ORDENES = {
    'popularidad': 'popularity.desc',
    'puntaje': 'vote_average.desc',
    'nuevas': 'primary_release_date.desc',
    'antiguas': 'primary_release_date.asc',
    'titulo': 'title.asc',
}

# Tipos de acceso: clave del formulario -> with_watch_monetization_types de TMDB
ACCESOS = {
    'suscripcion': 'flatrate|free|ads',
    'alquiler': 'rent|buy',
    'todos': 'flatrate|free|ads|rent|buy',
}


def descubrir(filtros, pagina=1):
    """Catálogo con filtros y orden (endpoint /discover/movie de TMDB).

    filtros es un diccionario con claves opcionales:
    plataformas (lista de ids), orden, genero, desde, hasta, puntaje_min, idioma, acceso
    """
    parametros = {
        'watch_region': REGION,
        'sort_by': ORDENES.get(filtros.get('orden'), 'popularity.desc'),
        'include_adult': 'false',
        'page': pagina,
    }

    if filtros.get('plataformas'):
        # el | significa "en cualquiera de estas plataformas"
        parametros['with_watch_providers'] = '|'.join(str(p) for p in filtros['plataformas'])
    if filtros.get('plataformas') or filtros.get('acceso'):
        parametros['with_watch_monetization_types'] = ACCESOS.get(filtros.get('acceso'), ACCESOS['suscripcion'])

    if filtros.get('genero'):
        parametros['with_genres'] = filtros['genero']
    if filtros.get('desde'):
        parametros['primary_release_date.gte'] = f"{filtros['desde']}-01-01"
    if filtros.get('hasta'):
        parametros['primary_release_date.lte'] = f"{filtros['hasta']}-12-31"
    if filtros.get('puntaje_min'):
        parametros['vote_average.gte'] = filtros['puntaje_min']
    if filtros.get('idioma'):
        parametros['with_original_language'] = filtros['idioma']

    # "Más nuevas": solo películas ya estrenadas (TMDB tiene algunas anunciadas para 2030)
    if filtros.get('orden') == 'nuevas' and not filtros.get('hasta'):
        parametros['primary_release_date.lte'] = date.today().isoformat()

    # Mínimo de votos, para no mostrar películas casi desconocidas o mal cargadas
    if filtros.get('orden') == 'puntaje' or filtros.get('puntaje_min'):
        parametros['vote_count.gte'] = 200
    elif filtros.get('orden') == 'titulo':
        parametros['vote_count.gte'] = 50
    elif filtros.get('orden') in ('nuevas', 'antiguas'):
        parametros['vote_count.gte'] = 10

    return preparar_lista(consultar('/discover/movie', **parametros))


def por_plataforma(id_plataforma, pagina=1):
    """Películas disponibles en una plataforma en Argentina (suscripción o gratis)."""
    return descubrir({'plataformas': [id_plataforma]}, pagina)


def generos():
    """Lista de géneros de películas en castellano: [(id, nombre), ...]"""
    datos = consultar('/genre/movie/list')
    return [(g['id'], g['name']) for g in datos.get('genres', [])]


def plataformas_argentina():
    """Lista de plataformas disponibles en Argentina, ordenadas por importancia."""
    datos = consultar('/watch/providers/movie', watch_region=REGION)
    resultados = datos.get('results', [])
    resultados.sort(key=lambda p: p.get('display_priorities', {}).get(REGION, p.get('display_priority', 999)))
    return [preparar_plataforma(p) for p in resultados]


def detalle(id_pelicula):
    """Ficha completa: datos, reparto, tráiler y dónde verla."""
    datos = consultar(
        f'/movie/{id_pelicula}',
        append_to_response='credits,videos,watch/providers,recommendations,similar,release_dates',
        include_video_language='es,en',
    )
    pelicula = preparar_pelicula(datos)
    pelicula['generos'] = [g['name'] for g in datos.get('genres', [])]
    pelicula['duracion'] = datos.get('runtime')
    pelicula['frase'] = datos.get('tagline', '')
    pelicula['votos'] = datos.get('vote_count', 0)

    creditos = datos.get('credits', {})
    pelicula['directores'] = [c['name'] for c in creditos.get('crew', []) if c.get('job') == 'Director']
    pelicula['reparto'] = [
        {'nombre': a.get('name'), 'personaje': a.get('character'), 'foto': imagen(a.get('profile_path'), 'w185')}
        for a in creditos.get('cast', [])[:10]
    ]

    # Tráiler: preferimos uno de YouTube que sea "Trailer"
    pelicula['trailer'] = ''
    videos = [v for v in datos.get('videos', {}).get('results', []) if v.get('site') == 'YouTube']
    videos.sort(key=lambda v: (v.get('type') != 'Trailer', not v.get('official', False)))
    if videos:
        pelicula['trailer'] = 'https://www.youtube.com/watch?v=' + videos[0]['key']

    # Dónde verla en Argentina
    proveedores = datos.get('watch/providers', {}).get('results', {}).get(REGION, {})
    pelicula['link_donde_ver'] = proveedores.get('link', '')
    pelicula['donde_ver'] = [
        ('Incluida en tu suscripción', [preparar_plataforma(p) for p in proveedores.get('flatrate', [])]),
        ('Gratis', [preparar_plataforma(p) for p in proveedores.get('free', [])]),
        ('Gratis con publicidad', [preparar_plataforma(p) for p in proveedores.get('ads', [])]),
        ('Para alquilar', [preparar_plataforma(p) for p in proveedores.get('rent', [])]),
        ('Para comprar', [preparar_plataforma(p) for p in proveedores.get('buy', [])]),
    ]
    # quitamos los grupos vacíos
    pelicula['donde_ver'] = [(grupo, lista) for grupo, lista in pelicula['donde_ver'] if lista]

    # Plataformas donde se ve SIN pagar aparte (suscripción o gratis): las usa "¿Qué plataforma me conviene?"
    pelicula['plataformas_incluida'] = [
        preparar_plataforma(p)
        for p in proveedores.get('flatrate', []) + proveedores.get('free', []) + proveedores.get('ads', [])
    ]

    # Estreno en cines en Argentina (release_dates: tipo 2 = limitado, 3 = en cines)
    pelicula['estreno_cines_ar'] = fecha_estreno_cines(datos)

    # Recomendadas por TMDB; si no hay, usamos las "similares"
    recomendadas = datos.get('recommendations', {}).get('results', []) or datos.get('similar', {}).get('results', [])
    pelicula['recomendadas'] = [preparar_pelicula(p) for p in recomendadas[:12]]
    return pelicula


def fecha_estreno_cines(datos):
    """Devuelve la fecha de estreno en cines en Argentina (o None si TMDB no la informa)."""
    for pais in datos.get('release_dates', {}).get('results', []):
        if pais.get('iso_3166_1') != REGION:
            continue
        fechas = []
        for estreno in pais.get('release_dates', []):
            if estreno.get('type') in (2, 3):  # 2 = estreno limitado, 3 = estreno en cines
                try:
                    fechas.append(date.fromisoformat((estreno.get('release_date') or '')[:10]))
                except ValueError:
                    pass
        if fechas:
            return min(fechas)
    return None


def en_cines():
    """Películas en cartelera en Argentina."""
    return preparar_lista(consultar('/movie/now_playing', region=REGION, page=1))[0]


def proximos_estrenos():
    """Próximos estrenos en Argentina, ordenados por fecha.
    TMDB también incluye reestrenos de películas viejas (ej.: Rocky, de 1977):
    nos quedamos solo con las que se estrenan de hoy en adelante."""
    hoy = date.today()
    peliculas = []
    for pagina in (1, 2):
        datos = consultar('/movie/upcoming', region=REGION, page=pagina)
        for p in datos.get('results', []):
            try:
                fecha = date.fromisoformat(p.get('release_date') or '')  # texto -> fecha
            except ValueError:
                continue
            if fecha >= hoy:
                pelicula = preparar_pelicula(p)
                pelicula['fecha'] = fecha
                peliculas.append(pelicula)
    peliculas.sort(key=lambda p: p['fecha'])
    return peliculas[:24]
