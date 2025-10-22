from django.core.validators import MinValueValidator, MaxValueValidator
from decimal import Decimal

from django.db import models
from django.conf import settings


BLOQUEO_CHOICES = (
    (1, 'No Bloqueado'),
    (2, 'Bloqueado'),
)


class CommonInfo(models.Model):
    created_at = models.DateTimeField("Created at", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Created by",
        blank=True,
        null=True,
        related_name="%(app_label)s_%(class)s_created",
        on_delete=models.SET_NULL  # Mejor que DO_NOTHING
    )
    last_modified_at = models.DateTimeField("Last modified at", auto_now=True)
    last_modified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Last modified by",
        blank=True,
        null=True,
        related_name="%(app_label)s_%(class)s_lastmodified",
        on_delete=models.SET_NULL  # Mejor que DO_NOTHING
    )

    def save(self, *args, **kwargs):
        # Obtener el usuario de kwargs si existe
        user = kwargs.pop('user', None)

        # Si es un nuevo registro y hay usuario
        if not self.pk and user:
            self.created_by = user

        # Si hay usuario (para creación o modificación)
        if user:
            self.last_modified_by = user

        super().save(*args, **kwargs)

    class Meta:
        abstract = True
        default_permissions = ()



class Empresas(CommonInfo):
    nombre = models.CharField(max_length=50)
    codigo = models.IntegerField(unique=True, null=True)

    class Meta:
        db_table = 'grupo_empresas'
        verbose_name = 'Empresa'
        verbose_name_plural = 'Empresas'
        default_permissions = ()

    def __str__(self):
        return self.nombre

CHOICES_DOCUMENTO = (
    ('1', 'Cédula paraguaya'),
    ('2', 'Pasaporte'),
    ('3', 'Cédula extranjera'),
    ('4', 'Carnet de residencia'),
    ('5', 'Innominado'),
    ('6', 'Tarjeta Diplomática de exoneración fiscal'),
    ('9', 'Otro'),
)



class Sequence(models.Model):
    name = models.CharField("Nombre", max_length=255)
    code = models.CharField("Código", max_length=50, unique=True)  # 'sale.order', 'account.move', 'stock.picking'
    prefix = models.CharField("Prefijo", max_length=10, default="")
    suffix = models.CharField("Sufijo", max_length=10, blank=True, default="")
    padding = models.IntegerField("Dígitos", default=5, validators=[MinValueValidator(1), MaxValueValidator(10)])
    next_number = models.IntegerField("Próximo Número", default=1)
    empresa = models.ForeignKey('Empresas', on_delete=models.CASCADE)
    active = models.BooleanField("Activo", default=True)
    create_date = models.DateTimeField(auto_now_add=True)
    write_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sequence"
        verbose_name = "Secuencia"
        verbose_name_plural = "Secuencias"
        default_permissions = ()

    def __str__(self):
        return f"{self.name} ({self.prefix}-{str(self.next_number).zfill(self.padding)})"

    def get_next_number(self):
        """Obtiene el próximo número y actualiza la secuencia"""
        next_num = self.next_number
        self.next_number += 1
        self.save()
        return f"{self.prefix}{str(next_num).zfill(self.padding)}{self.suffix}"


class Establishment(models.Model):
    empresa = models.ForeignKey(Empresas, verbose_name="Empresa", on_delete=models.CASCADE)
    codigo = models.CharField("Código", max_length=3)  # 001, 002
    nombre = models.CharField("Nombre", max_length=100)
    direccion = models.TextField("Dirección")
    telefono = models.CharField("Teléfono", max_length=20, blank=True, null=True)
    email = models.EmailField("Email", blank=True, null=True)
    activo = models.BooleanField("Activo", default=True)
    create_date = models.DateTimeField(auto_now_add=True)
    write_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "establishment"
        verbose_name = "Punto de Emisión"
        verbose_name_plural = "Puntos de Emisión"
        unique_together = ('empresa', 'codigo')
        default_permissions = ()

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"


class Timbrado(models.Model):
    ESTADOS_TIMBRADO = (
        ('active', 'Activo'),
        ('expired', 'Expirado'),
        ('cancelled', 'Cancelado'),
    )

    numero = models.CharField("Número de Timbrado", max_length=8)  # 12345678
    establecimiento = models.ForeignKey(Establishment, verbose_name="Establecimiento", on_delete=models.CASCADE)
    fecha_inicio = models.DateField("Fecha de Inicio")
    fecha_vencimiento = models.DateField("Fecha de Vencimiento")
    estado = models.CharField("Estado", max_length=20, choices=ESTADOS_TIMBRADO, default='active')
    numero_inicial = models.IntegerField("Número Inicial", default=1)
    numero_final = models.IntegerField("Número Final")
    numero_actual = models.IntegerField("Número Actual", default=1)
    create_date = models.DateTimeField(auto_now_add=True)
    write_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "timbrado"
        verbose_name = "Timbrado"
        verbose_name_plural = "Timbrados"
        default_permissions = ()

    def __str__(self):
        return f"Timbrado {self.numero} - {self.establecimiento}"

    @property
    def activo(self):
        from django.utils import timezone
        return self.estado == 'active' and self.fecha_vencimiento >= timezone.now().date()

    def get_next_factura_number(self):
        """Obtiene el próximo número de factura para este timbrado"""
        if self.numero_actual > self.numero_final:
            raise ValueError("Se ha alcanzado el límite de numeración para este timbrado")

        next_num = self.numero_actual
        self.numero_actual += 1
        self.save()
        return f"{self.establecimiento.codigo}-{str(next_num).zfill(7)}"


class StockLocation(models.Model):
    TIPO_UBICACION = (
        ('internal', 'Interno'),
        ('customer', 'Cliente'),
        ('vendor', 'Proveedor'),
        ('inventory', 'Inventario'),
        ('production', 'Producción'),
    )

    name = models.CharField("Nombre", max_length=255)
    code = models.CharField("Código", max_length=10)
    tipo = models.CharField("Tipo", max_length=20, choices=TIPO_UBICACION, default='internal')
    empresa = models.ForeignKey('Empresas', verbose_name="Empresa", on_delete=models.CASCADE)
    active = models.BooleanField("Activo", default=True)
    parent = models.ForeignKey('self', verbose_name="Ubicación Padre", on_delete=models.CASCADE,
                               null=True, blank=True, related_name='child_locations')
    create_date = models.DateTimeField(auto_now_add=True)
    write_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "stock_location"
        verbose_name = "Ubicación de Stock"
        verbose_name_plural = "Ubicaciones de Stock"
        unique_together = ('empresa', 'code')
        default_permissions = ()

    def __str__(self):
        return f"{self.code} - {self.name}"



# =============================================================================
# 5. CONDICIONES DE PAGO
# =============================================================================
class PaymentTerm(models.Model):
    name = models.CharField("Nombre", max_length=255)  # "Contado", "30 días", "60 días FF"
    active = models.BooleanField("Activo", default=True)
    empresa = models.ForeignKey(Empresas, verbose_name="Empresa", on_delete=models.CASCADE, null=True, blank=True)
    create_date = models.DateTimeField(auto_now_add=True)
    write_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "payment_term"
        verbose_name = "Condición de Pago"
        verbose_name_plural = "Condiciones de Pago"
        default_permissions = ()

    def __str__(self):
        return self.name


class PaymentTermLine(models.Model):
    payment_term = models.ForeignKey(PaymentTerm, verbose_name="Condición de Pago",
                                     on_delete=models.CASCADE, related_name='line_ids')
    value = models.CharField("Valor", max_length=20, choices=[
        ('percent', 'Porcentaje'),
        ('fixed', 'Monto Fijo'),
        ('balance', 'Saldo')
    ], default='percent')
    value_amount = models.DecimalField("Monto/Porcentaje", max_digits=10, decimal_places=2,
                                       validators=[MinValueValidator(Decimal('0.00'))])
    days = models.IntegerField("Días", default=0, validators=[MinValueValidator(0)])
    day_of_the_month = models.IntegerField("Día del Mes", null=True, blank=True,
                                           validators=[MinValueValidator(1), MaxValueValidator(31)])
    option = models.CharField("Opción", max_length=20, choices=[
        ('day_after', 'Días después de'),
        ('day_following_month', 'Días del mes siguiente'),
        ('day_current_month', 'Días del mes actual')
    ], default='day_after')
    sequence = models.IntegerField("Secuencia", default=10)

    class Meta:
        db_table = "payment_term_line"
        verbose_name = "Línea de Condición de Pago"
        verbose_name_plural = "Líneas de Condiciones de Pago"
        ordering = ['sequence', 'id']
        default_permissions = ()

    def __str__(self):
        if self.value == 'balance':
            return f"Saldo - {self.days} días"
        return f"{self.value_amount}% - {self.days} días"

class SalesTeam(models.Model):
    name = models.CharField("Nombre", max_length=255)
    code = models.CharField("Código", max_length=10, unique=True)
    active = models.BooleanField("Activo", default=True)
    empresa = models.ForeignKey('Empresas', verbose_name="Empresa", on_delete=models.CASCADE)
    create_date = models.DateTimeField(auto_now_add=True)
    write_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sales_team"
        verbose_name = "Equipo de Ventas"
        verbose_name_plural = "Equipos de Ventas"
        default_permissions = ()

    def __str__(self):
        return self.name

class Salesperson(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, verbose_name="Usuario",
                              on_delete=models.CASCADE, related_name='salesperson')
    team = models.ForeignKey(SalesTeam, verbose_name="Equipo", on_delete=models.SET_NULL,
                           null=True, blank=True)
    code = models.CharField("Código", max_length=10, unique=True)
    active = models.BooleanField("Activo", default=True)
    commission_rate = models.DecimalField("Comisión %", max_digits=5, decimal_places=2,
                                        default=0, validators=[MinValueValidator(Decimal('0.00'))])
    create_date = models.DateTimeField(auto_now_add=True)
    write_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "salesperson"
        verbose_name = "Vendedor"
        verbose_name_plural = "Vendedores"
        default_permissions = ()

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.code})"


class Country(models.Model):
    address_view_id = models.IntegerField(null=True)
    currency_id = models.IntegerField(null=True)
    phone_code = models.IntegerField(null=True)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    code = models.CharField(max_length=2, unique=True)
    name_position = models.CharField(max_length=255, null=True)
    name = models.JSONField()
    vat_label = models.JSONField(null=True)
    address_format = models.TextField(null=True)
    state_required = models.BooleanField(default=False)
    zip_required = models.BooleanField(default=False)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)
    enforce_cities = models.BooleanField(default=False, null=True, blank=True)
    code_alpha3 = models.CharField(max_length=255, null=True)

    class Meta:
        default_permissions = ()
        db_table = 'res_country'

    def __str__(self):
        name_dict = self.name
        if 'es_PY' in name_dict:
            return name_dict['es_PY']
        elif 'en_US' in name_dict:
            return name_dict['en_US']
        else:
            return "Nombre no disponible"


class Departamentos(models.Model):
    codigo = models.IntegerField(unique=True)
    nombre = models.CharField(max_length=50)

    class Meta:
        db_table = "departamentos"
        default_permissions = ()

    def __str__(self):
        return self.nombre



class Distritos(models.Model):
    codigo = models.IntegerField(unique=True)
    departamento = models.ForeignKey(Departamentos, on_delete=models.CASCADE)
    nombre = models.CharField(max_length=50)

    class Meta:
        db_table = "distritos"
        default_permissions = ()

    def __str__(self):
        return self.nombre

    def distrito_con_departamento(self):
        return f"{self.nombre} - {self.departamento.nombre}"


class Ciudades(models.Model):
    codigo = models.IntegerField(unique=True)
    distrito = models.ForeignKey(Distritos, on_delete=models.CASCADE)
    nombre = models.CharField(max_length=50)

    class Meta:
        db_table = "ciudades"
        default_permissions = ()

    def __str__(self):
        return self.nombre


class Barrios(models.Model):
    codigo = models.IntegerField(unique=True)
    ciudad = models.ForeignKey(Ciudades, on_delete=models.CASCADE, to_field='codigo')
    nombre = models.CharField(max_length=50)

    class Meta:
        db_table = "barrios"
        default_permissions = ()

    def __str__(self):
        return self.nombre



class Partners(CommonInfo):
    name1 = models.CharField("Razon Social", max_length=255, null=True)
    name2 = models.CharField("Nombre de fantasia", max_length=255, blank=True, null=True)
    fiscal_code = models.CharField("RUC", max_length=30, unique=True)
    tipo_documento = models.CharField("Tipo de documento", max_length=2, default='1', choices=CHOICES_DOCUMENTO, null=True, blank=True)
    nro_documento = models.CharField("Número de documento", max_length=255, null=True, blank=True, unique=True)
    address = models.CharField("Dirección 1", max_length=255, blank=True, null=True)
    address2 = models.CharField("Dirección 2", max_length=255, blank=True, null=True)
    phone = models.CharField("Teléfono", max_length=100, null=True, blank=True)
    mobile = models.CharField("Celular", max_length=100, blank=True, null=True)
    country = models.ForeignKey(Country, verbose_name="País", default=185, null=True, blank=True, on_delete=models.SET_NULL)
    departamento = models.ForeignKey(Departamentos, verbose_name="Departamento", to_field='codigo', on_delete=models.SET_NULL, null=True, blank=True)
    distrito = models.ForeignKey(Distritos, verbose_name="Distrito", on_delete=models.SET_NULL, null=True, blank=True)
    ciudad = models.ForeignKey(Ciudades, verbose_name="Ciudad", on_delete=models.SET_NULL, null=True, blank=True)
    barrio = models.ForeignKey(Barrios, verbose_name="Barrio", on_delete=models.SET_NULL, null=True, blank=True)
    email = models.EmailField("Correo electrónico", null=True)
    contribuyente = models.BooleanField(default=True, null=True, blank=True)
    is_active = models.BooleanField(default=True, null=True, blank=True)
    facturacion_diferida = models.BooleanField(default=False, blank=True, null=True)
    comercial = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "partners"
        default_permissions = ()
        verbose_name = "Socio"
        verbose_name_plural = "Socios de Negocios"

    def __str__(self):
        return self.name1 or "Cliente sin nombre"


class Direcciones(CommonInfo):
    partner = models.ForeignKey(Partners, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='direcciones_partners')
    name1 = models.CharField(max_length=200)
    name2 = models.CharField(max_length=200, null=True, blank=True)
    address = models.CharField(max_length=100, blank=True, null=True)
    ciudad = models.ForeignKey(Ciudades, on_delete=models.SET_NULL, null=True, blank=True)
    distancia = models.DecimalField(max_digits=15, decimal_places=4, blank=True, null=True)
    is_active = models.BooleanField()
    email = models.EmailField(null=True, blank=True)


    class Meta:
        db_table = "direcciones"
        default_permissions = ()



class DatosPartnersPorEmpresa(CommonInfo):
    partner = models.ForeignKey(Partners, on_delete=models.CASCADE)
    empresa = models.ForeignKey(Empresas, models.SET_NULL, null=True, related_name='datos_empresas')
    bank_credit_limit = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    credit_limit = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    total_facturado = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)

    class Meta:
        db_table = "datos_partners_por_empresa"
        default_permissions = ()
        unique_together = ("empresa", "partner")
