from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Los usuarios usan el modelo User que ya trae Django (django.contrib.auth).
# La información de las películas NO se guarda acá: se consulta en vivo a la API de TMDB.
# En la base guardamos solo lo que es propio de CineFlux.


class PeliculaGuardada(models.Model):
    """Una película en "Mi lista" de un usuario."""
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mi_lista')
    tmdb_id = models.PositiveIntegerField('ID en TMDB')
    titulo = models.CharField(max_length=200)
    poster = models.URLField(max_length=300, blank=True)
    anio = models.CharField('año', max_length=4, blank=True)
    vista = models.BooleanField(default=False)
    nota = models.CharField(max_length=200, blank=True)
    fecha_agregada = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'película guardada'
        verbose_name_plural = 'películas guardadas (Mi lista)'
        ordering = ['vista', '-fecha_agregada']
        constraints = [
            # un usuario no puede guardar dos veces la misma película
            models.UniqueConstraint(fields=['usuario', 'tmdb_id'], name='pelicula_unica_por_usuario'),
        ]

    def __str__(self):
        return f"{self.titulo} ({self.usuario.username})"


class PlataformaUsuario(models.Model):
    """Plataformas de streaming que el usuario tiene contratadas ("Mis plataformas")."""
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='plataformas')
    provider_id = models.PositiveIntegerField('ID de la plataforma en TMDB')
    nombre = models.CharField(max_length=100)
    logo = models.URLField(max_length=300, blank=True)

    class Meta:
        verbose_name = 'plataforma del usuario'
        verbose_name_plural = 'plataformas de los usuarios'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'provider_id'], name='plataforma_unica_por_usuario'),
        ]

    def __str__(self):
        return f"{self.nombre} ({self.usuario.username})"


class DisponibilidadExtra(models.Model):
    """Opciones legales que TMDB no informa (ej.: Cine.ar Play, funciones en cines).
    Las carga el administrador desde /admin/."""
    TIPOS = [
        ('gratis', 'Gratis'),
        ('suscripcion', 'Suscripción'),
        ('alquiler', 'Alquiler / compra'),
        ('cine', 'En cines'),
    ]

    tmdb_id = models.PositiveIntegerField('ID de la película en TMDB')
    titulo_pelicula = models.CharField('título de la película', max_length=200)
    plataforma = models.CharField(max_length=100)
    tipo = models.CharField(max_length=20, choices=TIPOS, default='gratis')
    url = models.URLField('enlace', max_length=300)
    nota = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = 'disponibilidad extra'
        verbose_name_plural = 'disponibilidades extra (cargadas a mano)'
        ordering = ['titulo_pelicula', 'plataforma']

    def __str__(self):
        return f"{self.titulo_pelicula} en {self.plataforma}"


class Resena(models.Model):
    """Reseña de un usuario sobre una película: puntaje de 1 a 5 estrellas y comentario."""
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resenas')
    tmdb_id = models.PositiveIntegerField('ID de la película en TMDB')
    titulo_pelicula = models.CharField('película', max_length=200)
    puntaje = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comentario = models.TextField(max_length=1000, blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_modificacion = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'reseña'
        verbose_name_plural = 'reseñas'
        ordering = ['-fecha_modificacion']
        constraints = [
            # cada usuario puede dejar UNA reseña por película (después la puede editar)
            models.UniqueConstraint(fields=['usuario', 'tmdb_id'], name='resena_unica_por_usuario'),
        ]

    def estrellas(self):
        return '★' * self.puntaje + '☆' * (5 - self.puntaje)

    def __str__(self):
        return f"{self.usuario.username} - {self.titulo_pelicula} ({self.puntaje}/5)"


class Consulta(models.Model):
    ASUNTOS = [
        ('general', 'Consulta general'),
        ('plataforma', 'Avisar dónde ver una película'),
        ('cuenta', 'Problema con mi cuenta'),
        ('otro', 'Otro'),
    ]

    nombre = models.CharField(max_length=100)
    email = models.EmailField()
    asunto = models.CharField(max_length=20, choices=ASUNTOS, default='general')
    mensaje = models.TextField()
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    respondida = models.BooleanField(default=False)
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)  # si estaba logueado

    class Meta:
        verbose_name = 'consulta'
        verbose_name_plural = 'consultas'
        ordering = ['-fecha_creacion']

    def __str__(self):
        return f"{self.nombre} - {self.get_asunto_display()}"
