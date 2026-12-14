# 🎬 CineFlux

**Guía de películas que te dice dónde verlas de forma legal en Argentina**: por suscripción, alquiler, compra, gratis o en cines.

Aplicación web hecha con **Python, Django y Django REST Framework**. Consulta en vivo la API de **TMDB**, tiene usuarios con listas personales, reseñas, una **API REST propia con autenticación por token** y **50 tests automáticos**.

🔗 **Demo online:** https://sergiodfonticelli.pythonanywhere.com
👤 Usuario de prueba: `demo` · Contraseña: `cineflux-demo` (puede usar todo el sitio, pero no modificar la cuenta)

![Inicio de CineFlux](docs/capturas/inicio.png)

---

## ✨ Funcionalidades

**Películas**
- Búsqueda de cualquier película y ficha completa: sinopsis, reparto, tráiler, puntaje y recomendaciones.
- **Dónde verla en Argentina**, agrupado por tipo: incluida en la suscripción, gratis, alquiler o compra.
- Si la película **está en cines** y todavía no llegó a plataformas, muestra los links a las cadenas de cine.
- **Catálogo con orden y filtros**: plataforma, tipo de acceso, género, años, puntaje mínimo e idioma.
- Páginas por plataforma (Netflix, Disney+, Prime Video…) y sección de **estrenos**.

**Usuarios**
- Registro con validación de contraseñas seguras, login y cambio de contraseña.
- **Mis plataformas**: cada usuario marca los servicios que tiene contratados.
- **Mi lista**: películas guardadas, marcadas como vistas y con notas (se actualiza sin recargar la página, vía la API).
- **"¿Qué plataforma me conviene?"**: analiza tu lista y te dice qué suscripción (o qué combinación de dos) cubre más películas.
- **Reseñas** con puntaje de 1 a 5 estrellas y promedio por película.
- Panel de administración de usuarios (CRUD) solo para el staff.

**API REST propia** (Django REST Framework)
- `GET/POST /api/mi-lista/` y `GET/PATCH/DELETE /api/mi-lista/<id>/` para manejar la lista de cada usuario.
- Autenticación por **token** (`POST /api/token/`) o por sesión. Sin credenciales responde `401`.

| Ficha de película | Catálogo con filtros |
|---|---|
| ![Ficha](docs/capturas/pelicula.png) | ![Catálogo](docs/capturas/catalogo.png) |
| **Mi lista** | **¿Qué plataforma me conviene?** |
| ![Mi lista](docs/capturas/mi_lista.png) | ![Me conviene](docs/capturas/me_conviene.png) |

---

## 🛠️ Tecnologías

| Parte | Tecnología |
|---|---|
| Lenguaje | Python 3.12 |
| Framework web | Django 5.2 (vistas, ORM, formularios, sesiones, admin) |
| API propia | Django REST Framework (serializers, ViewSets, routers, tokens) |
| Base de datos | SQLite |
| API externa | [TMDB](https://www.themoviedb.org/) con `requests` y caché de 1 hora |
| Frontend | Templates de Django, Bootstrap 5, crispy-forms y JavaScript (`fetch`) |
| Tests | `django.test` + `unittest.mock` (TMDB simulado: corren sin internet) |
| Deploy | PythonAnywhere |

---

## 🧱 Cómo está organizado

```
cineflux/            Configuración del proyecto (settings, urls)
app/
├── models.py        Películas guardadas, plataformas del usuario, reseñas, consultas
├── views.py         Lógica de cada página
├── tmdb.py          Cliente de la API de TMDB (con caché y manejo de errores)
├── api.py           API REST: serializer y ViewSet de "Mi lista"
├── formulario.py    Formularios: registro, filtros, reseñas, contacto
├── tests.py         50 tests automáticos
├── management/      Comando crear_demo (cuenta de demostración)
├── templates/       HTML (todas las páginas heredan de base.html)
└── static/          CSS e imágenes
```

**Algunas decisiones de diseño**
- **Todas las llamadas a TMDB pasan por una sola función** (`tmdb.consultar`), que cachea cada respuesta una hora y convierte los errores de red o de la API en mensajes claros para el usuario.
- **Las películas no se guardan en la base de datos**: se piden en vivo a TMDB. La base guarda solo lo propio del sitio (usuarios, listas, plataformas, reseñas).
- **Los tests no dependen de internet**: TMDB se reemplaza por datos falsos con `unittest.mock.patch`.
- **Los secretos van en un archivo `.env`** que no se sube al repositorio.
- **La cuenta demo es pública pero está protegida**: se puede usar todo el sitio, pero no cambiar su contraseña ni sus datos.

---

## 🚀 Cómo correrlo en tu computadora

Necesitás **Python 3.10 o superior** y una **clave gratuita de TMDB** ([se pide acá](https://www.themoviedb.org/settings/api)).

**Windows (rápido):** doble clic en `instalar.bat`, completá `TMDB_API_KEY` en el archivo `.env` que se crea, y después doble clic en `iniciar.bat`.

**Paso a paso (Windows, Linux o Mac):**
```bash
git clone https://github.com/sergiodfonticelli-glitch/cineflux.git
cd cineflux

python -m venv venv
# Windows:      venv\Scripts\activate
# Linux / Mac:  source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # en Windows: copy .env.example .env
# editá .env y completá TMDB_API_KEY

python manage.py migrate
python manage.py crear_demo         # crea el usuario demo / cineflux-demo
python manage.py createsuperuser    # opcional: tu usuario administrador
python manage.py runserver
```
Abrí http://127.0.0.1:8000

## ✅ Tests

```bash
python manage.py test app
```
50 tests que cubren registro y login, CRUD de usuarios, la API con tokens, cookies y sesiones, reseñas, filtros, "Mi lista" y la cuenta demo. No necesitan internet ni clave de TMDB. En Windows: `tests.bat`.

---

## 👥 Créditos

Proyecto realizado como **Trabajo Práctico Final de la materia Desarrollo Web** (Grupo 6):

- **Sergio Fonticelli**
- Kennet Iparraguirre Cuevas
- Fabrizio Tiziano Olivera
- Franco Donatiello

Durante el desarrollo usamos **inteligencia artificial (Claude) como asistente de programación**: para generar y revisar código, depurar errores y escribir los tests.

**Datos:** información de películas de [TMDB](https://www.themoviedb.org/). *Este producto usa la API de TMDB pero no está respaldado ni certificado por TMDB.* Disponibilidad en plataformas provista por [JustWatch](https://www.justwatch.com/ar). Proyecto educativo, sin fines comerciales.
