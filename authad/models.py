from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.contrib.auth.models import AbstractUser
from django.db import models

from core.models import Empresas


class CustomUser(AbstractUser):
    foto_perfil = models.ImageField("Foto de Perfil", upload_to='profiles/', null=True, blank=True)
    telefono = models.CharField("Teléfono", max_length=20, blank=True, null=True)
    direccion = models.TextField("Dirección", blank=True, null=True)
    empresa_default = models.ForeignKey(Empresas, on_delete=models.SET_NULL, null=True, blank=True,
                                        verbose_name="Empresa por Defecto", related_name='usuarios_default')
    empresas_disponibles = models.ManyToManyField(Empresas, blank=True, verbose_name="Empresas Disponibles",
                                                  related_name='usuarios_disponibles')
    tema_oscuro = models.BooleanField("Tema Oscuro", default=False)
    idioma = models.CharField("Idioma", max_length=10, default='es',
                              choices=[('es', 'Español'), ('en', 'English')])
    notificaciones_email = models.BooleanField("Notificaciones por Email", default=True)
    notificaciones_sistema = models.BooleanField("Notificaciones del Sistema", default=True)

    class Meta:
        # app_label = 'auth_user'
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'
        # default_permissions = ()

    def __str__(self):
        full_name = self.get_full_name()
        return f"{full_name} ({self.username})" if full_name else self.username

    @property
    def nombre_completo(self):
        return self.get_full_name()

    def tiene_acceso_empresa(self, empresa):
        return self.empresas_disponibles.filter(id=empresa.id).exists()

    def cambiar_empresa_default(self, empresa):
        if self.tiene_acceso_empresa(empresa):
            self.empresa_default = empresa
            self.save()
            return True
        return False


class Modulo(models.Model):
    TIPOS_MODULO = [
        ('core', 'Core'),
        ('contabilidad', 'Contabilidad'),
        ('facturacion', 'Facturación'),
        ('compras', 'Compras'),
        ('ventas', 'Ventas'),
        ('inventario', 'Inventario'),
        ('rrhh', 'Recursos Humanos'),
        ('reportes', 'Reportes'),
    ]

    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, null=True)
    icono = models.CharField(max_length=50, blank=True, null=True)
    ruta = models.CharField(max_length=200)
    tipo = models.CharField(max_length=20, choices=TIPOS_MODULO, default='core')
    activo = models.BooleanField(default=True)
    color = models.CharField(max_length=7, default='#3B82F6')  # Código hexadecimal
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Módulo"
        verbose_name_plural = "Módulos"
        ordering = ['nombre']
        default_permissions = ()

    def __str__(self):
        return self.nombre


class VistaModulo(models.Model):
    TIPOS_VISTA = [
        ('list', 'Lista'),
        ('create', 'Crear'),
        ('detail', 'Detalle'),
        ('edit', 'Editar'),
        ('report', 'Reporte'),
        ('dashboard', 'Dashboard'),
        ('config', 'Configuración'),
    ]

    modulo = models.ForeignKey(Modulo, on_delete=models.CASCADE, related_name='vistas')
    nombre = models.CharField(max_length=100)
    ruta = models.CharField(max_length=200)
    tipo = models.CharField(max_length=20, choices=TIPOS_VISTA)
    icono = models.CharField(max_length=50, blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)
    orden = models.IntegerField(default=0)
    activo = models.BooleanField(default=True)
    permisos_requeridos = models.CharField(max_length=200, blank=True, null=True)
    es_destacada = models.BooleanField(default=False)  # Para vistas principales
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Vista de Módulo"
        verbose_name_plural = "Vistas de Módulo"
        ordering = ['modulo', 'orden', 'nombre']
        unique_together = ['modulo', 'ruta']
        default_permissions = ()

    def __str__(self):
        return f"{self.modulo.nombre} - {self.nombre}"


class UsuarioModuloOrden(models.Model):
    usuario = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    modulo = models.ForeignKey(Modulo, on_delete=models.CASCADE)
    orden = models.IntegerField(default=0)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Orden de módulo por usuario"
        verbose_name_plural = "Orden de módulos por usuario"
        unique_together = ['usuario', 'modulo']
        ordering = ['usuario', 'orden']
        default_permissions = ()

    def __str__(self):
        return f"{self.usuario.username} - {self.modulo.nombre} (Orden: {self.orden})"


class Notificacion(models.Model):
    TIPOS_NOTIFICACION = [
        ('info', 'Información'),
        ('warning', 'Advertencia'),
        ('error', 'Error'),
        ('success', 'Éxito'),
    ]

    usuario = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    titulo = models.CharField(max_length=200)
    mensaje = models.TextField()
    tipo = models.CharField(max_length=20, choices=TIPOS_NOTIFICACION, default='info')
    leida = models.BooleanField(default=False)
    ruta_destino = models.CharField(max_length=200, blank=True, null=True)
    modulo = models.ForeignKey(Modulo, on_delete=models.SET_NULL, blank=True, null=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_leida = models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = "Notificación"
        verbose_name_plural = "Notificaciones"
        ordering = ['-fecha_creacion']
        default_permissions = ()

    def __str__(self):
        return f"{self.titulo} - {self.usuario.username}"

    def marcar_como_leida(self):
        self.leida = True
        self.fecha_leida = timezone.now()
        self.save()