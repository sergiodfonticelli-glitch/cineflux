from django.contrib import admin

from .models import Consulta, DisponibilidadExtra, PeliculaGuardada, PlataformaUsuario, Resena


class PeliculaGuardadaAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'anio', 'usuario', 'vista', 'fecha_agregada')
    list_filter = ('vista',)
    search_fields = ('titulo', 'usuario__username')
    readonly_fields = ('fecha_agregada',)


class PlataformaUsuarioAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'usuario', 'provider_id')
    search_fields = ('nombre', 'usuario__username')


class DisponibilidadExtraAdmin(admin.ModelAdmin):
    list_display = ('titulo_pelicula', 'plataforma', 'tipo', 'tmdb_id')
    list_filter = ('tipo', 'plataforma')
    search_fields = ('titulo_pelicula', 'plataforma')


class ResenaAdmin(admin.ModelAdmin):
    list_display = ('titulo_pelicula', 'usuario', 'puntaje', 'fecha_modificacion')
    list_filter = ('puntaje',)
    search_fields = ('titulo_pelicula', 'usuario__username', 'comentario')
    readonly_fields = ('fecha_creacion', 'fecha_modificacion')


class ConsultaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'email', 'asunto', 'fecha_creacion', 'respondida')
    list_filter = ('asunto', 'respondida')
    list_editable = ('respondida',)
    readonly_fields = ('fecha_creacion',)


admin.site.register(PeliculaGuardada, PeliculaGuardadaAdmin)
admin.site.register(PlataformaUsuario, PlataformaUsuarioAdmin)
admin.site.register(DisponibilidadExtra, DisponibilidadExtraAdmin)
admin.site.register(Resena, ResenaAdmin)
admin.site.register(Consulta, ConsultaAdmin)
