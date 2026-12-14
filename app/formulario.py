from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.forms import ModelForm

from .models import Consulta, Resena


class RegistroForm(UserCreationForm):
    """Formulario de registro: el UserCreationForm de Django + nombre, apellido y email."""
    first_name = forms.CharField(label='Nombre', max_length=150, required=False)
    last_name = forms.CharField(label='Apellido', max_length=150, required=False)
    email = forms.EmailField(label='Email', required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ['username', 'first_name', 'last_name', 'email']


class UsuarioModificarForm(ModelForm):
    """Formulario para la U del CRUD (modificar un usuario)."""
    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'is_active', 'is_staff']
        labels = {
            'username': 'Usuario',
            'first_name': 'Nombre',
            'last_name': 'Apellido',
            'is_active': 'Activo',
            'is_staff': 'Es administrador (staff)',
        }


class BuscarUsuarioForm(forms.Form):
    """Formulario de consulta de usuarios (buscador)."""
    q = forms.CharField(
        label='',
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Buscar por usuario, nombre o email', 'class': 'form-control', 'type': 'search'}),
    )


class ConsultaForm(ModelForm):
    """Formulario de consultas de los usuarios (página de contacto)."""
    class Meta:
        model = Consulta
        fields = ['nombre', 'email', 'asunto', 'mensaje']
        widgets = {
            'mensaje': forms.Textarea(attrs={'rows': 4}),
        }


class FiltrosForm(forms.Form):
    """Formulario para ordenar y filtrar el catálogo (se envía por GET)."""
    ORDENES = [
        ('popularidad', 'Más populares'),
        ('puntaje', 'Mejor puntuadas'),
        ('nuevas', 'Más nuevas'),
        ('antiguas', 'Más antiguas'),
        ('titulo', 'Título (A-Z)'),
    ]
    PUNTAJES = [('', 'Cualquiera'), ('5', '5 o más'), ('6', '6 o más'), ('7', '7 o más'), ('8', '8 o más')]
    IDIOMAS = [
        ('', 'Cualquiera'), ('es', 'Español'), ('en', 'Inglés'), ('fr', 'Francés'),
        ('it', 'Italiano'), ('pt', 'Portugués'), ('ja', 'Japonés'), ('ko', 'Coreano'),
    ]
    ACCESOS = [
        ('suscripcion', 'Suscripción o gratis'),
        ('alquiler', 'Alquiler o compra'),
        ('todos', 'Cualquier forma'),
    ]

    orden = forms.ChoiceField(label='Ordenar por', choices=ORDENES, required=False)
    plataforma = forms.ChoiceField(label='Plataforma', required=False)
    acceso = forms.ChoiceField(label='Cómo verla', choices=ACCESOS, required=False)
    genero = forms.ChoiceField(label='Género', required=False)
    desde = forms.IntegerField(label='Desde (año)', min_value=1900, max_value=2100, required=False)
    hasta = forms.IntegerField(label='Hasta (año)', min_value=1900, max_value=2100, required=False)
    puntaje_min = forms.ChoiceField(label='Puntaje mínimo', choices=PUNTAJES, required=False)
    idioma = forms.ChoiceField(label='Idioma original', choices=IDIOMAS, required=False)

    def __init__(self, *args, generos=(), plataformas=(), con_mis_plataformas=False, con_plataforma=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['genero'].choices = [('', 'Todos')] + [(str(i), nombre) for i, nombre in generos]
        if con_plataforma:
            opciones = [('', 'Todas')]
            if con_mis_plataformas:
                opciones.append(('mias', '★ Solo mis plataformas'))
            opciones += [(str(p['id']), p['nombre']) for p in plataformas]
            self.fields['plataforma'].choices = opciones
        else:
            del self.fields['plataforma']  # en la página de una plataforma ya está elegida
        for campo in self.fields.values():
            campo.widget.attrs['class'] = 'form-select form-select-sm' if isinstance(campo, forms.ChoiceField) else 'form-control form-control-sm'
        self.fields['desde'].widget.attrs['placeholder'] = 'Ej.: 1990'
        self.fields['hasta'].widget.attrs['placeholder'] = 'Ej.: 2026'

    def clean(self):
        datos = super().clean()
        if datos.get('desde') and datos.get('hasta') and datos['desde'] > datos['hasta']:
            raise forms.ValidationError('El año "desde" no puede ser mayor que el año "hasta".')
        return datos

    def cantidad_activos(self):
        """Cuántos filtros eligió el usuario (para mostrarlo en el botón)."""
        if not self.is_bound or not self.is_valid():
            return 0
        return sum(1 for nombre, valor in self.cleaned_data.items()
                   if nombre not in ('orden', 'acceso') and valor not in (None, ''))


class ResenaForm(ModelForm):
    """Formulario para dejar o editar una reseña en la ficha de una película."""
    ESTRELLAS = [(5, '★★★★★  Excelente'), (4, '★★★★☆  Muy buena'), (3, '★★★☆☆  Buena'),
                 (2, '★★☆☆☆  Regular'), (1, '★☆☆☆☆  Mala')]

    puntaje = forms.TypedChoiceField(label='Tu puntaje', choices=ESTRELLAS, coerce=int)

    class Meta:
        model = Resena
        fields = ['puntaje', 'comentario']
        labels = {'comentario': 'Tu comentario (opcional)'}
        widgets = {
            'comentario': forms.Textarea(attrs={'rows': 3, 'placeholder': '¿Qué te pareció?'}),
        }
