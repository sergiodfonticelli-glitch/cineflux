from django.contrib import admin
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from app import api, views

# El router de DRF arma solo las rutas de la API:
# /api/mi-lista/        -> listar (GET) y agregar (POST)
# /api/mi-lista/<id>/   -> ver (GET), modificar (PUT/PATCH) y borrar (DELETE)
router = DefaultRouter()
router.register(r'mi-lista', api.MiListaViewSet, basename='mi-lista')

urlpatterns = [
    path('admin/', admin.site.urls),

    # Páginas generales
    path('', views.inicio, name='inicio'),
    path('nosotros/', views.nosotros, name='nosotros'),
    path('contacto/', views.contacto, name='contacto'),

    # Registro, ingreso y salida
    path('registrarse/', views.registrarse, name='registrarse'),
    path('loguearse/', views.loguearse, name='loguearse'),
    path('cerrar_sesion/', views.cerrar_sesion, name='cerrar_sesion'),

    # Películas (consultas a la API de TMDB)
    path("catalogo/", views.catalogo, name="catalogo"),  # catálogo con orden y filtros
    path('buscar/', views.buscar, name='buscar'),
    path('pelicula/<int:tmdb_id>/', views.pelicula, name='pelicula'),
    path('pelicula/<int:tmdb_id>/guardar/', views.guardar_pelicula, name='guardar_pelicula'),
    path('pelicula/<int:tmdb_id>/resena/', views.guardar_resena, name='guardar_resena'),
    path('resena/<int:resena_id>/borrar/', views.borrar_resena, name='borrar_resena'),
    path('estrenos/', views.estrenos, name='estrenos'),
    path('plataformas/', views.plataformas, name='plataformas'),
    path('plataformas/<int:id_plataforma>/', views.plataforma, name='plataforma'),

    # Funciones de cada usuario
    path('mi_lista/', views.mi_lista, name='mi_lista'),
    path('me_conviene/', views.me_conviene, name='me_conviene'),
    path('mis_plataformas/', views.mis_plataformas, name='mis_plataformas'),

    # CRUD de usuarios
    path('usuarios/', views.usuarios, name='usuarios'),
    path('usuarios/crear/', views.crear_usuario, name='crear_usuario'),
    path('usuarios/modificar/<int:usuario_id>/', views.modificar_usuario, name='modificar_usuario'),
    path('usuarios/borrar/<int:usuario_id>/', views.borrar_usuario, name='borrar_usuario'),
    path('cambiar_contrasena/', views.cambiar_contrasena, name='cambiar_contrasena'),  # el usuario cambia su clave

    # Token y cookies
    path('token/', views.mi_token, name='mi_token'),
    path('token/regenerar/', views.regenerar_token, name='regenerar_token'),
    path('cookies/', views.cookies, name='cookies'),

    # API REST propia
    path('api/', include(router.urls)),
    path('api/token/', obtain_auth_token, name='api_token'),  # POST usuario+contraseña -> devuelve el token
    path('api-auth/', include('rest_framework.urls')),        # login de la API navegable
]
