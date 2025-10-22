from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    # Campos que se mostrarán en la lista de usuarios
    list_display = ('username', 'email', 'nombre_completo', 'empresa_default', 'tema_oscuro', 'is_staff', 'is_active')

    # Campos por los que se puede filtrar
    list_filter = ('tema_oscuro', 'idioma', 'notificaciones_email', 'notificaciones_sistema', 'is_staff', 'is_active', 'groups')

    # Campos por los que se puede buscar
    search_fields = ('username', 'email', 'first_name', 'last_name', 'telefono')

    # Camposets para el formulario de edición
    fieldsets = UserAdmin.fieldsets + (
        ('Información Personal Adicional', {
            'fields': (
                'foto_perfil',
                'telefono',
                'direccion'
            )
        }),
        ('Configuración de Empresas', {
            'fields': (
                'empresa_default',
                'empresas_disponibles'
            )
        }),
        ('Preferencias de Usuario', {
            'fields': (
                'tema_oscuro',
                'idioma',
                'notificaciones_email',
                'notificaciones_sistema'
            )
        }),
    )

    # Filtro horizontal para relaciones ManyToMany
    filter_horizontal = ('empresas_disponibles', 'groups', 'user_permissions')

    # Campos de solo lectura
    readonly_fields = ('last_login', 'date_joined')