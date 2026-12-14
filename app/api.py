"""
API REST propia de CineFlux (Django REST Framework).

"Mi lista" de cada usuario. Necesita sesión iniciada o Token:
GET    /api/mi-lista/        ver mis películas guardadas
POST   /api/mi-lista/        agregar una (tmdb_id, titulo, ...)
PATCH  /api/mi-lista/<id>/   modificar (ej.: marcar como vista)
DELETE /api/mi-lista/<id>/   quitar de la lista

Ejemplo con Token:
curl http://127.0.0.1:8000/api/mi-lista/ -H "Authorization: Token <tu token>"
"""
from rest_framework import permissions, serializers, viewsets

from .models import PeliculaGuardada


class PeliculaGuardadaSerializer(serializers.ModelSerializer):
    # Convierte el objeto a JSON y valida los datos que llegan
    class Meta:
        model = PeliculaGuardada
        fields = ['id', 'tmdb_id', 'titulo', 'poster', 'anio', 'vista', 'nota', 'fecha_agregada']
        read_only_fields = ['fecha_agregada']

    def validate_tmdb_id(self, valor):
        usuario = self.context['request'].user
        repetida = PeliculaGuardada.objects.filter(usuario=usuario, tmdb_id=valor)
        if self.instance:  # al modificar, no se compara consigo misma
            repetida = repetida.exclude(id=self.instance.id)
        if repetida.exists():
            raise serializers.ValidationError('Esa película ya está en tu lista.')
        return valor


class MiListaViewSet(viewsets.ModelViewSet):
    serializer_class = PeliculaGuardadaSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # cada usuario ve SOLO su lista
        return PeliculaGuardada.objects.filter(usuario=self.request.user)

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)
