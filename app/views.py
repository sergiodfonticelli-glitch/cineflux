from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from rest_framework.authtoken.models import Token

from . import tmdb
from .formulario import (BuscarUsuarioForm, ConsultaForm, FiltrosForm, RegistroForm, ResenaForm,
                         UsuarioModificarForm)
from .models import Consulta, DisponibilidadExtra, PeliculaGuardada, PlataformaUsuario, Resena


# ---------------------------------------------------------------------------
# Funciones de ayuda
# ---------------------------------------------------------------------------

# Cadenas de cine de Argentina: no hay una API gratuita con horarios, así que
# llevamos al usuario a la cartelera oficial de cada cadena.
CADENAS_DE_CINE = [
    ('Cinemark', 'https://www.cinemark.com.ar/'),
    ('Cinépolis', 'https://www.cinepolis.com.ar/'),
    ('Showcase', 'https://www.todoshowcase.com/'),
]
DIAS_EN_CARTELERA = 75  # cuántos días después del estreno consideramos que sigue en cines


def estado_en_cines(tmdb_id, estreno):
    """Devuelve 'en_cines', 'proximamente' o None según la fecha de estreno en Argentina."""
    hoy = timezone.localdate()
    try:
        if tmdb_id in {p['id'] for p in tmdb.en_cines()}:  # está en la cartelera actual de TMDB
            return 'en_cines'
    except tmdb.ErrorTMDB:
        pass
    if estreno:
        if estreno > hoy:
            return 'proximamente'
        if (hoy - estreno).days <= DIAS_EN_CARTELERA:
            return 'en_cines'
    return None


def solo_staff(request):
    """Devuelve True si el usuario NO es staff (y deja un mensaje de error)."""
    if not request.user.is_staff:
        messages.error(request, 'Solo un administrador (staff) puede hacer esa acción.')
        return True
    return False


def es_cuenta_demo(usuario):
    """La cuenta demo es pública: cualquiera puede usarla, pero nadie puede cambiarle los datos ni la contraseña."""
    return usuario.is_authenticated and usuario.username == settings.DEMO_USERNAME


def numero_de_pagina(request):
    """Lee ?page= de la dirección. Si viene algo raro, usa la página 1."""
    try:
        pagina = int(request.GET.get('page', 1))
    except ValueError:
        pagina = 1
    return max(1, min(pagina, tmdb.MAX_PAGINAS))


def paginacion(request, pagina, total_paginas):
    """Arma los enlaces "anterior" y "siguiente" conservando la búsqueda (?q=)."""
    parametros = request.GET.copy()
    anterior = siguiente = None
    if pagina > 1:
        parametros['page'] = pagina - 1
        anterior = '?' + parametros.urlencode()
    if pagina < total_paginas:
        parametros['page'] = pagina + 1
        siguiente = '?' + parametros.urlencode()
    return {'pagina': pagina, 'total_paginas': total_paginas, 'anterior': anterior, 'siguiente': siguiente}


def ids_mis_plataformas(user):
    """IDs de las plataformas que el usuario tiene contratadas."""
    if not user.is_authenticated:
        return set()
    return set(user.plataformas.values_list('provider_id', flat=True))


# ---------------------------------------------------------------------------
# Páginas generales
# ---------------------------------------------------------------------------

def inicio(request):
    peliculas, plataformas_top, error = [], [], None
    try:
        peliculas, _ = tmdb.populares()          # consulta a la API de TMDB
        plataformas_top = tmdb.plataformas_argentina()[:12]
    except tmdb.ErrorTMDB as e:
        error = str(e)

    return render(request, 'inicio.html', {
        'peliculas': peliculas[:18],
        'plataformas': plataformas_top,
        'mis_plataformas': ids_mis_plataformas(request.user),
        'error': error,
    })


def nosotros(request):
    return render(request, 'nosotros.html')


def contacto(request):
    """Formulario de consultas de los usuarios."""
    if request.method == 'GET':
        datos_iniciales = {}
        if request.user.is_authenticated:  # si está logueado, completamos nombre y email
            datos_iniciales = {
                'nombre': request.user.get_full_name() or request.user.username,
                'email': request.user.email,
            }
        form = ConsultaForm(initial=datos_iniciales)
    else:
        form = ConsultaForm(request.POST)
        if form.is_valid():
            consulta = form.save(commit=False)  # todavía no se guarda en la base
            if request.user.is_authenticated:
                consulta.usuario = request.user
            consulta.save()
            messages.success(request, '¡Gracias! Recibimos tu consulta y te responderemos pronto.')
            return redirect('contacto')

    mis_consultas = None
    if request.user.is_authenticated:
        mis_consultas = Consulta.objects.filter(usuario=request.user)

    return render(request, 'contacto.html', {
        'form': form,
        'mis_consultas': mis_consultas,
    })


# ---------------------------------------------------------------------------
# Registro, ingreso y cierre de sesión
# ---------------------------------------------------------------------------

def registrarse(request):
    if request.method == 'GET':
        return render(request, 'registrarse.html', {'form': RegistroForm()})
    else:
        username = request.POST.get('username', '').strip()
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')

        if not username:
            return render(request, 'registrarse.html', {
                'form': RegistroForm(),
                'error': 'Tenés que escribir un nombre de usuario',
            })

        if password1 != password2:
            return render(request, 'registrarse.html', {
                'form': RegistroForm(),
                'error': 'Las contraseñas no coinciden',
            })

        # Validamos que la contraseña sea segura (largo mínimo, no muy común, etc.)
        try:
            validate_password(password1, User(username=username))
        except ValidationError as e:
            return render(request, 'registrarse.html', {
                'form': RegistroForm(),
                'error': ' '.join(e.messages),
            })

        try:
            user = User.objects.create_user(
                username=username,
                password=password1,
                email=request.POST.get('email', ''),
                first_name=request.POST.get('first_name', ''),
                last_name=request.POST.get('last_name', ''),
            )
            user.save()  # guarda el usuario en la base de datos
            Token.objects.get_or_create(user=user)  # le creamos su token de la API
            login(request, user)  # crea la sesión (cookie sessionid)
            request.session['inicio_sesion'] = timezone.localtime().strftime('%d/%m/%Y %H:%M:%S')
            messages.success(request, f'¡Bienvenido/a a CineFlux, {user.username}! '
                                      'Elegí qué plataformas tenés para saber dónde ver cada película.')
            return redirect('mis_plataformas')
        except IntegrityError:
            # el username es único: si ya existe, la base de datos tira IntegrityError
            return render(request, 'registrarse.html', {
                'form': RegistroForm(),
                'error': 'El usuario ya existe',
            })


def loguearse(request):
    if request.method == 'GET':
        return render(request, 'loguearse.html', {'form': AuthenticationForm()})
    else:
        user = authenticate(
            request,
            username=request.POST.get('username', ''),
            password=request.POST.get('password', ''),
        )
        if user is None:
            return render(request, 'loguearse.html', {
                'form': AuthenticationForm(),
                'error': 'Usuario o contraseña incorrectos',
            })
        else:
            login(request, user)  # inicia la sesión
            Token.objects.get_or_create(user=user)
            request.session['inicio_sesion'] = timezone.localtime().strftime('%d/%m/%Y %H:%M:%S')
            messages.success(request, f'Hola de nuevo, {user.username}.')

            # si venía de una página protegida (?next=/mi_lista/), lo devolvemos ahí
            siguiente = request.GET.get('next')
            if siguiente and url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
                return redirect(siguiente)
            return redirect('inicio')


def cerrar_sesion(request):
    logout(request)  # borra la sesión del usuario
    messages.info(request, 'Cerraste sesión. ¡Hasta la próxima función!')
    return redirect('inicio')


# ---------------------------------------------------------------------------
# Películas: consultas a la API de TMDB
# ---------------------------------------------------------------------------

def buscar(request):
    texto = request.GET.get('q', '').strip()
    pagina = numero_de_pagina(request)
    peliculas, paginas, error = [], None, None

    if texto:
        try:
            peliculas, total = tmdb.buscar(texto, pagina)
            paginas = paginacion(request, pagina, total)
        except tmdb.ErrorTMDB as e:
            error = str(e)

    return render(request, 'buscar.html', {
        'texto': texto,
        'peliculas': peliculas,
        'paginas': paginas,
        'error': error,
    })


def pelicula(request, tmdb_id):
    """Ficha de una película: información + dónde verla en Argentina."""
    try:
        datos = tmdb.detalle(tmdb_id)
    except tmdb.ErrorTMDB as e:
        return render(request, 'pelicula.html', {'error': str(e)})

    # Marcamos las plataformas que el usuario ya tiene contratadas
    mias = ids_mis_plataformas(request.user)
    puedo_verla = False
    for grupo, plataformas_grupo in datos['donde_ver']:
        for p in plataformas_grupo:
            p['la_tengo'] = p['id'] in mias
            if p['la_tengo'] and grupo != 'Para alquilar' and grupo != 'Para comprar':
                puedo_verla = True

    en_mi_lista = (
        request.user.is_authenticated
        and PeliculaGuardada.objects.filter(usuario=request.user, tmdb_id=tmdb_id).exists()
    )

    # Reseñas de los usuarios de CineFlux
    resenas = Resena.objects.filter(tmdb_id=tmdb_id).select_related('usuario')
    resumen = resenas.aggregate(promedio=Avg('puntaje'), cantidad=Count('id'))
    mi_resena = None
    if request.user.is_authenticated:
        mi_resena = resenas.filter(usuario=request.user).first()

    cines = estado_en_cines(tmdb_id, datos['estreno_cines_ar'])

    return render(request, 'pelicula.html', {
        'p': datos,
        'cines': cines,
        'cadenas_de_cine': CADENAS_DE_CINE,
        'extras': DisponibilidadExtra.objects.filter(tmdb_id=tmdb_id),
        'puedo_verla': puedo_verla,
        'tiene_plataformas': bool(mias),
        'en_mi_lista': en_mi_lista,
        'resenas': resenas,
        'promedio': resumen['promedio'],
        'cantidad_resenas': resumen['cantidad'],
        'mi_resena': mi_resena,
        'form_resena': ResenaForm(instance=mi_resena),
    })


@login_required
def guardar_resena(request, tmdb_id):
    """Crea o modifica la reseña del usuario para una película."""
    if request.method != 'POST':
        return redirect('pelicula', tmdb_id=tmdb_id)

    mi_resena = Resena.objects.filter(usuario=request.user, tmdb_id=tmdb_id).first()
    form = ResenaForm(request.POST, instance=mi_resena)  # con instance= modifica la existente
    if form.is_valid():
        resena = form.save(commit=False)
        if mi_resena is None:  # es nueva: completamos usuario y película
            try:
                titulo = tmdb.detalle(tmdb_id)['titulo']
            except tmdb.ErrorTMDB:
                titulo = f'Película {tmdb_id}'
            resena.usuario = request.user
            resena.tmdb_id = tmdb_id
            resena.titulo_pelicula = titulo
        resena.save()
        messages.success(request, '¡Gracias! Guardamos tu reseña.' if mi_resena is None else 'Actualizamos tu reseña.')
    else:
        messages.error(request, 'Revisá la reseña: el puntaje tiene que ser de 1 a 5 estrellas.')
    return redirect(reverse('pelicula', args=[tmdb_id]) + '#resenas')


@login_required
def borrar_resena(request, resena_id):
    """Borra una reseña: la puede borrar su autor o un administrador."""
    resena = get_object_or_404(Resena, id=resena_id)
    if request.method == 'POST':
        if resena.usuario == request.user or request.user.is_staff:
            resena.delete()
            messages.info(request, 'Reseña borrada.')
        else:
            messages.error(request, 'Solo podés borrar tus propias reseñas.')
    return redirect(reverse('pelicula', args=[resena.tmdb_id]) + '#resenas')


@login_required
def guardar_pelicula(request, tmdb_id):
    """Agrega o quita una película de "Mi lista"."""
    if request.method != 'POST':
        return redirect('pelicula', tmdb_id=tmdb_id)

    guardada = PeliculaGuardada.objects.filter(usuario=request.user, tmdb_id=tmdb_id).first()
    if guardada:
        guardada.delete()
        messages.info(request, f'Quitaste "{guardada.titulo}" de tu lista.')
        return redirect('pelicula', tmdb_id=tmdb_id)

    try:
        datos = tmdb.detalle(tmdb_id)
    except tmdb.ErrorTMDB as e:
        messages.error(request, str(e))
        return redirect('pelicula', tmdb_id=tmdb_id)

    PeliculaGuardada.objects.create(
        usuario=request.user,
        tmdb_id=tmdb_id,
        titulo=datos['titulo'],
        poster=datos['poster'],
        anio=datos['anio'],
    )
    messages.success(request, f'Agregaste "{datos["titulo"]}" a tu lista.')
    return redirect('pelicula', tmdb_id=tmdb_id)


def plataformas(request):
    try:
        lista = tmdb.plataformas_argentina()
        error = None
    except tmdb.ErrorTMDB as e:
        lista, error = [], str(e)

    return render(request, 'plataformas.html', {
        'plataformas': lista,
        'mis_plataformas': ids_mis_plataformas(request.user),
        'error': error,
    })


def armar_filtros(request, con_plataforma=True):
    """Crea el formulario de filtros con lo que vino en la dirección (?orden=...&genero=...)
    y devuelve (form, filtros) listo para tmdb.descubrir()."""
    mias = ids_mis_plataformas(request.user)
    form = FiltrosForm(
        request.GET or None,
        generos=tmdb.generos(),
        plataformas=tmdb.plataformas_argentina()[:40] if con_plataforma else (),
        con_mis_plataformas=bool(mias),
        con_plataforma=con_plataforma,
    )

    filtros = {}
    if form.is_bound:
        form.is_valid()  # valida; cleaned_data guarda los campos correctos aunque otro tenga error
        # nos quedamos solo con los campos que el usuario completó
        filtros = {campo: valor for campo, valor in form.cleaned_data.items() if valor not in (None, '')}
        if form.non_field_errors():  # "desde" mayor que "hasta": ignoramos los años
            filtros.pop('desde', None)
            filtros.pop('hasta', None)

    plataforma_elegida = filtros.pop('plataforma', '')
    if plataforma_elegida == 'mias':
        filtros['plataformas'] = sorted(mias)
    elif plataforma_elegida:
        filtros['plataformas'] = [int(plataforma_elegida)]
    return form, filtros


def catalogo(request):
    """Catálogo general con orden y filtros (consulta /discover/movie de TMDB)."""
    pagina = numero_de_pagina(request)
    form, peliculas, paginas, error = None, [], None, None
    try:
        form, filtros = armar_filtros(request)
        peliculas, total = tmdb.descubrir(filtros, pagina)
        paginas = paginacion(request, pagina, total)
    except tmdb.ErrorTMDB as e:
        error = str(e)

    return render(request, 'catalogo.html', {
        'form': form,
        'peliculas': peliculas,
        'paginas': paginas,
        'error': error,
    })


def plataforma(request, id_plataforma):
    """Películas de una plataforma (ej.: ¿qué hay en Netflix?), con orden y filtros."""
    pagina = numero_de_pagina(request)
    nombre, logo, form, peliculas, paginas, error = 'Plataforma', '', None, [], None, None
    try:
        for p in tmdb.plataformas_argentina():
            if p['id'] == id_plataforma:
                nombre, logo = p['nombre'], p['logo']
                break
        form, filtros = armar_filtros(request, con_plataforma=False)
        filtros['plataformas'] = [id_plataforma]
        peliculas, total = tmdb.descubrir(filtros, pagina)
        paginas = paginacion(request, pagina, total)
    except tmdb.ErrorTMDB as e:
        error = str(e)

    return render(request, 'plataforma.html', {
        'nombre': nombre,
        'logo': logo,
        'form': form,
        'peliculas': peliculas,
        'paginas': paginas,
        'error': error,
        'la_tengo': id_plataforma in ids_mis_plataformas(request.user),
    })


def estrenos(request):
    """Cartelera de cines y próximos estrenos en Argentina."""
    en_cines, proximos, error = [], [], None
    try:
        en_cines = tmdb.en_cines()
        proximos = tmdb.proximos_estrenos()
    except tmdb.ErrorTMDB as e:
        error = str(e)
    return render(request, 'estrenos.html', {
        'en_cines': en_cines,
        'proximos': proximos,
        'error': error,
    })


# ---------------------------------------------------------------------------
# Mi lista y Mis plataformas
# ---------------------------------------------------------------------------

@login_required
def mi_lista(request):
    """La página muestra la lista; marcar como vista y quitar se hace con
    JavaScript (fetch) contra nuestra API REST /api/mi-lista/."""
    return render(request, 'mi_lista.html', {
        'peliculas': PeliculaGuardada.objects.filter(usuario=request.user),
    })


def calcular_conveniencia(peliculas_guardadas):
    """Recibe películas de "Mi lista" y calcula en qué plataformas se pueden ver
    (incluidas en la suscripción o gratis). Devuelve un diccionario con:
      ranking: [{plataforma, peliculas}] de la que más cubre a la que menos
      sin_plataforma: películas que no están incluidas en ninguna
      combinacion: las 2 plataformas que juntas cubren más películas
    """
    cobertura = {}       # id de plataforma -> {'plataforma': {...}, 'peliculas': [...]}
    sin_plataforma = []

    for item in peliculas_guardadas:
        datos = tmdb.detalle(item.tmdb_id)  # usa la caché si ya se consultó
        vistas = set()
        for plat in datos['plataformas_incluida']:
            if plat['id'] in vistas:  # una plataforma puede aparecer en "flatrate" y "ads"
                continue
            vistas.add(plat['id'])
            cobertura.setdefault(plat['id'], {'plataforma': plat, 'peliculas': []})
            cobertura[plat['id']]['peliculas'].append(item)
        if not vistas:
            sin_plataforma.append(item)

    ranking = sorted(cobertura.values(), key=lambda c: (-len(c['peliculas']), c['plataforma']['nombre']))

    # Mejor combinación de 2: la primera del ranking + la que más películas NUEVAS suma
    combinacion = None
    if len(ranking) >= 2:
        primera = ranking[0]
        cubiertas = {p.id for p in primera['peliculas']}
        mejor, suma = None, 0
        for opcion in ranking[1:]:
            nuevas = len({p.id for p in opcion['peliculas']} - cubiertas)
            if nuevas > suma:
                mejor, suma = opcion, nuevas
        if mejor:
            combinacion = {
                'plataformas': [primera['plataforma'], mejor['plataforma']],
                'total': len(cubiertas) + suma,
            }

    return {'ranking': ranking, 'sin_plataforma': sin_plataforma, 'combinacion': combinacion}


@login_required
def me_conviene(request):
    """¿Qué plataforma me conviene? Según las películas de "Mi lista"."""
    incluir_vistas = request.GET.get('todas') == '1'
    peliculas = PeliculaGuardada.objects.filter(usuario=request.user)
    if not incluir_vistas:
        peliculas = peliculas.filter(vista=False)  # por defecto, solo las que faltan ver
    peliculas = list(peliculas[:40])

    resultado, error = None, None
    if peliculas:
        try:
            resultado = calcular_conveniencia(peliculas)
        except tmdb.ErrorTMDB as e:
            error = str(e)

    return render(request, 'me_conviene.html', {
        'peliculas': peliculas,
        'total': len(peliculas),
        'resultado': resultado,
        'error': error,
        'incluir_vistas': incluir_vistas,
        'mis_plataformas': ids_mis_plataformas(request.user),
    })


@login_required
def mis_plataformas(request):
    try:
        todas = tmdb.plataformas_argentina()
    except tmdb.ErrorTMDB as e:
        messages.error(request, str(e))
        return redirect('inicio')

    if request.method == 'POST':
        elegidas = set()
        for valor in request.POST.getlist('plataformas'):
            if valor.isdigit():
                elegidas.add(int(valor))

        PlataformaUsuario.objects.filter(usuario=request.user).delete()
        PlataformaUsuario.objects.bulk_create([
            PlataformaUsuario(usuario=request.user, provider_id=p['id'], nombre=p['nombre'], logo=p['logo'])
            for p in todas if p['id'] in elegidas
        ])
        messages.success(request, 'Guardamos tus plataformas. Ahora las resaltamos en cada película.')
        return redirect('mis_plataformas')

    return render(request, 'mis_plataformas.html', {
        'plataformas': todas,
        'mis_plataformas': ids_mis_plataformas(request.user),
    })


# ---------------------------------------------------------------------------
# CRUD de usuarios
# ---------------------------------------------------------------------------

@login_required
def usuarios(request):
    """R del CRUD: lista los usuarios registrados, con buscador (solo staff)."""
    if solo_staff(request):
        return redirect('inicio')
    form = BuscarUsuarioForm(request.GET)
    lista = User.objects.all().order_by('username')

    busqueda = request.GET.get('q', '').strip()
    if busqueda:
        lista = lista.filter(
            Q(username__icontains=busqueda)
            | Q(first_name__icontains=busqueda)
            | Q(last_name__icontains=busqueda)
            | Q(email__icontains=busqueda)
        )

    return render(request, 'usuarios/usuarios.html', {
        'usuarios': lista,
        'form': form,
        'busqueda': busqueda,
    })


@login_required
def crear_usuario(request):
    """C del CRUD (solo staff)."""
    if solo_staff(request):
        return redirect('usuarios')

    if request.method == 'GET':
        form = RegistroForm()
    else:
        form = RegistroForm(request.POST)
        if form.is_valid():  # valida usuario repetido, contraseñas, etc.
            user = form.save()
            Token.objects.get_or_create(user=user)
            messages.success(request, f'Usuario "{user.username}" creado.')
            return redirect('usuarios')

    return render(request, 'usuarios/form_usuario.html', {
        'form': form,
        'titulo': 'Crear usuario',
    })


@login_required
def modificar_usuario(request, usuario_id):
    """U del CRUD. El staff modifica a cualquiera; un usuario común, solo a sí mismo."""
    usuario = get_object_or_404(User, id=usuario_id)

    es_el_mismo = request.user.id == usuario.id
    # a dónde volver: el staff a la lista de usuarios; un usuario común, a su perfil
    volver = 'usuarios' if request.user.is_staff else 'inicio'
    if not (request.user.is_staff or es_el_mismo):
        messages.error(request, 'Solo podés modificar tu propio usuario.')
        return redirect(volver)
    if usuario.is_superuser and not request.user.is_superuser:
        messages.error(request, 'No podés modificar a un superusuario.')
        return redirect(volver)
    if es_cuenta_demo(usuario) and not request.user.is_staff:
        messages.error(request, 'La cuenta demo no se puede modificar. Creá tu propia cuenta para probar esta función.')
        return redirect(volver)

    if request.method == 'POST':
        form = UsuarioModificarForm(request.POST, instance=usuario)
    else:
        form = UsuarioModificarForm(instance=usuario)

    # un usuario común no puede darse permisos de administrador
    if not request.user.is_staff:
        del form.fields['is_staff']
        del form.fields['is_active']

    if request.method == 'POST' and form.is_valid():
        form.save()
        if request.user.is_staff:
            messages.success(request, f'Usuario "{usuario.username}" modificado.')
            return redirect('usuarios')
        messages.success(request, 'Guardamos los cambios de tu perfil.')
        return redirect('modificar_usuario', usuario_id=usuario.id)

    return render(request, 'usuarios/form_usuario.html', {
        'form': form,
        'titulo': f'Modificar usuario: {usuario.username}',
        'es_mi_perfil': es_el_mismo,
    })


@login_required
def cambiar_contrasena(request):
    """El usuario cambia su propia contraseña (pide la actual y la nueva dos veces)."""
    if es_cuenta_demo(request.user):
        messages.error(request, 'La contraseña de la cuenta demo no se puede cambiar. Creá tu propia cuenta para probar esta función.')
        return redirect('inicio')
    if request.method == 'GET':
        form = PasswordChangeForm(request.user)
    else:
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():  # valida la actual, que las nuevas coincidan y que sea segura
            user = form.save()  # guarda la nueva contraseña (cifrada)
            # Al cambiar la contraseña, Django invalidaría la sesión actual.
            # update_session_auth_hash la actualiza para que el usuario siga logueado.
            update_session_auth_hash(request, user)
            messages.success(request, 'Tu contraseña se cambió correctamente.')
            return redirect('modificar_usuario', usuario_id=user.id)

    return render(request, 'usuarios/cambiar_contrasena.html', {'form': form})


@login_required
def borrar_usuario(request, usuario_id):
    """D del CRUD (solo staff). Primero pide confirmación (GET) y después borra (POST)."""
    if solo_staff(request):
        return redirect('usuarios')

    usuario = get_object_or_404(User, id=usuario_id)

    if usuario.id == request.user.id:
        messages.error(request, 'No podés borrar tu propio usuario mientras estás logueado.')
        return redirect('usuarios')
    if usuario.is_superuser and not request.user.is_superuser:
        messages.error(request, 'No podés borrar a un superusuario.')
        return redirect('usuarios')

    if request.method == 'POST':
        nombre = usuario.username
        usuario.delete()  # también borra su token, su lista y sus plataformas (CASCADE)
        messages.success(request, f'Usuario "{nombre}" borrado.')
        return redirect('usuarios')

    return render(request, 'usuarios/borrar_usuario.html', {'usuario': usuario})


# ---------------------------------------------------------------------------
# Token de usuarios
# ---------------------------------------------------------------------------

@login_required
def mi_token(request):
    token, creado = Token.objects.get_or_create(user=request.user)

    todos_los_tokens = None
    if request.user.is_staff:  # el staff ve los tokens de todos los usuarios
        todos_los_tokens = Token.objects.select_related('user').order_by('user__username')

    return render(request, 'token.html', {
        'token': token,
        'todos_los_tokens': todos_los_tokens,
        'url_api': request.build_absolute_uri('/api/mi-lista/'),
        'url_token': request.build_absolute_uri('/api/token/'),
    })


@login_required
def regenerar_token(request):
    if request.method == 'POST':
        Token.objects.filter(user=request.user).delete()
        Token.objects.create(user=request.user)
        messages.success(request, 'Generaste un token nuevo. El anterior ya no funciona.')
    return redirect('mi_token')


# ---------------------------------------------------------------------------
# Cookies y sesiones
# ---------------------------------------------------------------------------

@login_required
def cookies(request):
    """Cookies y sesiones (consigna 8). La ve cualquier usuario logueado (sus propias
    cookies y su sesión); las sesiones activas de TODOS los usuarios, solo el staff."""
    # Contador de visitas guardado en la SESIÓN (del lado del servidor)
    visitas = request.session.get('visitas', 0) + 1
    request.session['visitas'] = visitas

    # Cookie propia guardada en el NAVEGADOR
    ultima_visita = request.COOKIES.get('ultima_visita')

    # Lo que hay guardado dentro de la sesión
    datos_sesion = list(request.session.items())

    # Sesiones activas de todos los usuarios (solo staff)
    sesiones_activas = None
    if request.user.is_staff:
        sesiones_activas = []
        for sesion in Session.objects.filter(expire_date__gte=timezone.now()).order_by('-expire_date'):
            datos = sesion.get_decoded()
            id_usuario = datos.get('_auth_user_id')
            sesiones_activas.append({
                'clave': sesion.session_key[:10] + '…',
                'usuario': User.objects.filter(id=id_usuario).first() if id_usuario else None,
                'expira': sesion.expire_date,
                'es_la_mia': sesion.session_key == request.session.session_key,
            })

    response = render(request, 'cookies.html', {
        'cookies_navegador': sorted(request.COOKIES.items()),
        'session_key': request.session.session_key,
        'expira': request.session.get_expiry_date(),
        'datos_sesion': datos_sesion,
        'visitas': visitas,
        'ultima_visita': ultima_visita,
        'sesiones_activas': sesiones_activas,
    })

    # set_cookie: le pedimos al navegador que guarde una cookie por 30 días
    response.set_cookie(
        'ultima_visita',
        timezone.localtime().strftime('%d-%m-%Y_%H:%M:%S'),
        max_age=60 * 60 * 24 * 30,
    )
    return response
