from datetime import timezone
import datetime


from core.models import *
from decimal import Decimal, ROUND_HALF_UP
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator

# Estados comunes para varios modelos
ESTADO_PEDIDO = [
    ('draft', 'Borrador'),
    ('confirmed', 'Confirmado'),
    ('done', 'Realizado'),
    ('cancel', 'Cancelado')
]

ESTADO_FACTURA = [
    ('draft', 'Borrador'),
    ('posted', 'Publicada'),
    ('cancel', 'Cancelada')
]

TIPO_FACTURA = [
    ('out_invoice', 'Factura de Cliente'),
    ('in_invoice', 'Factura de Proveedor'),
    ('out_refund', 'Nota de Crédito de Cliente'),
    ('in_refund', 'Nota de Crédito de Proveedor')
]

class Currency(models.Model):
    name = models.CharField("Nombre", max_length=255)
    symbol = models.CharField("Símbolo", max_length=10)
    code = models.CharField("Código", max_length=3, unique=True)
    full_name = models.CharField("Nombre Completo", max_length=255, null=True, blank=True)
    rounding = models.DecimalField("Redondeo", max_digits=10, decimal_places=6, default=0.01)
    decimal_places = models.IntegerField("Decimales", default=2)
    active = models.BooleanField(default=True)
    position = models.CharField("Posición", max_length=255, default='after',
                               choices=[('before', 'Antes'), ('after', 'Después')])
    currency_unit_label = models.CharField("Etiqueta Unidad", max_length=255, null=True, blank=True)
    currency_subunit_label = models.CharField("Etiqueta Subunidad", max_length=255, null=True, blank=True)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "res_currency"
        default_permissions = ()
        verbose_name = "Moneda"
        verbose_name_plural = "Monedas"

    def __str__(self):
        return f"{self.name} ({self.code})"

    def convert_to(self, amount, to_currency, date=None, company=None, round_result=True):
        """Convierte un monto desde esta moneda a otra"""
        return CurrencyRate.convert_amount(amount, self, to_currency, date, company, round_result)

    def convert_from(self, amount, from_currency, date=None, company=None, round_result=True):
        """Convierte un monto desde otra moneda a esta"""
        return CurrencyRate.convert_amount(amount, from_currency, self, date, company, round_result)

class CurrencyRate(models.Model):
    currency = models.ForeignKey(Currency, on_delete=models.CASCADE, related_name='currency_rates')
    name = models.DateField("Fecha", default=datetime.date.today)
    rate = models.DecimalField("Tasa", max_digits=12, decimal_places=6,
                              validators=[MinValueValidator(Decimal('0.000001'))])
    company = models.ForeignKey('core.Empresas', on_delete=models.CASCADE, null=True, blank=True,
                                related_name='company_empresas')
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "res_currency_rate"
        default_permissions = ()
        verbose_name = "Tasa de Cambio"
        verbose_name_plural = "Tasas de Cambio"
        unique_together = ('currency', 'name', 'company')

    def __str__(self):
        return f"{self.currency.code} - {self.name}: {self.rate}"

    @classmethod
    def _find_rate(cls, from_currency, to_currency, date, company):
        """Busca tasa de cambio directa entre dos monedas"""
        try:
            rate_obj = cls.objects.get(
                currency=to_currency,
                name=date,
                company=company
            )
            return rate_obj.rate
        except cls.DoesNotExist:
            return None

    @classmethod
    def _get_base_currency(cls, company):
        """Obtiene la moneda base de la empresa"""
        # Aquí deberías implementar la lógica para obtener la moneda base
        # Por ahora retornamos None
        return None

    @classmethod
    def get_currency_rate(cls, from_currency, to_currency, date=None, company=None):
        """
        Obtiene la tasa de cambio entre dos monedas para una fecha específica

        Args:
            from_currency: Moneda origen (instancia de Currency o código)
            to_currency: Moneda destino (instancia de Currency o código)
            date: Fecha para la conversión (default: hoy)
            company: Empresa (opcional)

        Returns:
            Decimal: Tasa de cambio
        """
        if date is None:
            date = timezone.now().date()

        # Convertir códigos a instancias si es necesario
        if isinstance(from_currency, str):
            try:
                from_currency = Currency.objects.get(code=from_currency)
            except Currency.DoesNotExist:
                raise ValueError(f"Moneda origen no encontrada: {from_currency}")

        if isinstance(to_currency, str):
            try:
                to_currency = Currency.objects.get(code=to_currency)
            except Currency.DoesNotExist:
                raise ValueError(f"Moneda destino no encontrada: {to_currency}")

        # Si son la misma moneda, retornar 1
        if from_currency == to_currency:
            return Decimal('1.0')

        # Buscar tasa directa
        direct_rate = cls._find_rate(from_currency, to_currency, date, company)
        if direct_rate:
            return direct_rate

        # Buscar tasa inversa
        inverse_rate = cls._find_rate(to_currency, from_currency, date, company)
        if inverse_rate:
            return Decimal('1.0') / inverse_rate

        # Usar moneda base como intermediaria
        base_currency = cls._get_base_currency(company)
        if base_currency and base_currency not in [from_currency, to_currency]:
            rate_from_base = cls._find_rate(base_currency, from_currency, date, company)
            rate_to_base = cls._find_rate(base_currency, to_currency, date, company)

            if rate_from_base and rate_to_base:
                return rate_to_base / rate_from_base

        raise ValueError(
            f"No se encontró tasa de cambio para {from_currency.code} -> {to_currency.code} en la fecha {date}")

    @classmethod
    def convert_amount(cls, amount, from_currency, to_currency, date=None, company=None, round_result=True):
        """
        Convierte un monto de una moneda a otra

        Args:
            amount: Monto a convertir (Decimal)
            from_currency: Moneda origen
            to_currency: Moneda destino
            date: Fecha de conversión
            company: Empresa
            round_result: Si redondear el resultado

        Returns:
            Decimal: Monto convertido
        """
        if amount == 0:
            return Decimal('0.0')

        rate = cls.get_currency_rate(from_currency, to_currency, date, company)
        converted_amount = amount * rate

        if round_result:
            # Redondear según la configuración de la moneda destino
            if isinstance(to_currency, str):
                to_currency = Currency.objects.get(code=to_currency)

            decimal_places = to_currency.decimal_places
            rounding_factor = Decimal('1.' + '0' * decimal_places)
            converted_amount = converted_amount.quantize(rounding_factor, rounding=ROUND_HALF_UP)

        return converted_amount

    @classmethod
    def get_latest_rate(cls, currency, company=None):
        """
        Obtiene la tasa más reciente para una moneda
        """
        if isinstance(currency, str):
            currency = Currency.objects.get(code=currency)

        query = cls.objects.filter(currency=currency)
        if company:
            query = query.filter(company=company)

        latest_rate = query.order_by('-name').first()
        return latest_rate.rate if latest_rate else Decimal('1.0')



class ProductCategory(models.Model):
    name = models.CharField("Nombre", max_length=255)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True)
    complete_name = models.CharField("Nombre Completo", max_length=255, null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = "product_category"
        default_permissions = ()
        verbose_name = "Categoría de Producto"
        verbose_name_plural = "Categorías de Productos"

    def __str__(self):
        return self.name


class ProductTemplate(models.Model):
    name = models.CharField("Nombre", max_length=255)
    default_code = models.CharField("Referencia Interna", max_length=255, null=True, blank=True)
    list_price = models.DecimalField("Precio de Venta", max_digits=15, decimal_places=2, default=0)
    standard_price = models.DecimalField("Costo", max_digits=15, decimal_places=2, default=0)
    categ = models.ForeignKey(ProductCategory, on_delete=models.SET_NULL, null=True, blank=True)
    type = models.CharField("Tipo", max_length=255, default='consu',
                            choices=[('consu', 'Consumible'), ('service', 'Servicio')])
    sale_ok = models.BooleanField("Se puede vender", default=True)
    purchase_ok = models.BooleanField("Se puede comprar", default=True)
    active = models.BooleanField(default=True)
    description = models.TextField("Descripción", null=True, blank=True)
    description_purchase = models.TextField("Descripción Compras", null=True, blank=True)
    description_sale = models.TextField("Descripción Ventas", null=True, blank=True)

    class Meta:
        db_table = "product_template"
        default_permissions = ()
        verbose_name = "Plantilla de Producto"
        verbose_name_plural = "Plantillas de Productos"

    def __str__(self):
        return self.name


class ProductProduct(models.Model):
    default_location = models.ForeignKey(StockLocation, verbose_name="Ubicación Por Defecto",
                                       on_delete=models.SET_NULL, null=True, blank=True)
    product_tmpl = models.ForeignKey(ProductTemplate, on_delete=models.CASCADE)
    default_code = models.CharField("Referencia", max_length=255, null=True, blank=True)
    active = models.BooleanField(default=True)
    barcode = models.CharField("Código de Barras", max_length=255, null=True, blank=True)

    class Meta:
        db_table = "product_product"
        default_permissions = ()
        verbose_name = "Producto"
        verbose_name_plural = "Productos"

    def __str__(self):
        return f"{self.product_tmpl.name} [{self.default_code}]" if self.default_code else self.product_tmpl.name




class StockQuant(models.Model):
    product = models.ForeignKey(ProductProduct, verbose_name="Producto", on_delete=models.CASCADE)
    location = models.ForeignKey(StockLocation, verbose_name="Ubicación", on_delete=models.CASCADE)
    quantity = models.DecimalField("Cantidad", max_digits=15, decimal_places=2, default=0)
    reserved_quantity = models.DecimalField("Cantidad Reservada", max_digits=15, decimal_places=2, default=0)
    create_date = models.DateTimeField(auto_now_add=True)
    write_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "stock_quant"
        verbose_name = "Stock"
        verbose_name_plural = "Stocks"
        unique_together = ('product', 'location')
        default_permissions = ()

    def __str__(self):
        return f"{self.product} - {self.location}: {self.quantity}"

    @property
    def available_quantity(self):
        return self.quantity - self.reserved_quantity


class SaleOrder(models.Model):
    sequence = models.ForeignKey(Sequence, on_delete=models.PROTECT, null=True, blank=True)
    payment_term = models.ForeignKey(PaymentTerm, verbose_name="Condición de Pago",
                                   on_delete=models.SET_NULL, null=True, blank=True)
    salesperson = models.ForeignKey(Salesperson, verbose_name="Vendedor",
                                  on_delete=models.SET_NULL, null=True, blank=True)
    team = models.ForeignKey(SalesTeam, verbose_name="Equipo de Ventas",
                           on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField("Número de Pedido", max_length=255)
    partner = models.ForeignKey(Partners, verbose_name="Cliente", on_delete=models.CASCADE)
    partner_shipping = models.ForeignKey(Direcciones, verbose_name="Dirección de Entrega",
                                         on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name='shipping_orders')
    partner_invoice = models.ForeignKey(Direcciones, verbose_name="Dirección de Facturación",
                                        on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='invoice_orders')
    date_order = models.DateTimeField("Fecha de Pedido", auto_now_add=True)
    validity_date = models.DateField("Fecha de Validez", null=True, blank=True)
    empresa = models.ForeignKey(Empresas, on_delete=models.CASCADE)
    state = models.CharField("Estado", max_length=255, choices=ESTADO_PEDIDO, default='draft')
    pricelist = models.ForeignKey('ProductPricelist', on_delete=models.SET_NULL, null=True, blank=True)
    currency = models.ForeignKey(Currency, on_delete=models.CASCADE, related_name='sale_orders')
    amount_untaxed = models.DecimalField("Base Imponible", max_digits=15, decimal_places=2, default=0)
    amount_tax = models.DecimalField("Total Impuestos", max_digits=15, decimal_places=2, default=0)
    amount_total = models.DecimalField("Total", max_digits=15, decimal_places=2, default=0)
    note = models.TextField("Términos y Condiciones", null=True, blank=True)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "sale_order"
        default_permissions = ()
        verbose_name = "Pedido de Venta"
        verbose_name_plural = "Pedidos de Venta"

    def __str__(self):
        return self.name


class SaleOrderLine(models.Model):
    order = models.ForeignKey(SaleOrder, on_delete=models.CASCADE, related_name='order_lines')
    product = models.ForeignKey(ProductProduct, on_delete=models.CASCADE)
    name = models.TextField("Descripción")
    product_uom_qty = models.DecimalField("Cantidad", max_digits=15, decimal_places=2,
                                          validators=[MinValueValidator(Decimal('0.01'))])
    product_uom = models.CharField("Unidad de Medida", max_length=255, default='u')
    price_unit = models.DecimalField("Precio Unitario", max_digits=15, decimal_places=2)
    discount = models.DecimalField("Descuento (%)", max_digits=15, decimal_places=2, default=0)
    price_subtotal = models.DecimalField("Subtotal", max_digits=15, decimal_places=2)
    price_tax = models.DecimalField("Impuestos", max_digits=15, decimal_places=2, default=0)
    price_total = models.DecimalField("Total", max_digits=15, decimal_places=2)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "sale_order_line"
        default_permissions = ()


class PurchaseOrder(models.Model):
    name = models.CharField("Número de Orden", max_length=255)
    partner = models.ForeignKey(Partners, verbose_name="Proveedor", on_delete=models.CASCADE)
    partner_ref = models.CharField("Referencia del Proveedor", max_length=255, null=True, blank=True)
    date_order = models.DateTimeField("Fecha de Orden", auto_now_add=True)
    date_planned = models.DateTimeField("Fecha Prevista")
    empresa = models.ForeignKey(Empresas, on_delete=models.CASCADE)
    state = models.CharField("Estado", max_length=255, choices=ESTADO_PEDIDO, default='draft')
    currency = models.ForeignKey(Currency, on_delete=models.CASCADE, related_name='purchase_orders')
    amount_untaxed = models.DecimalField("Base Imponible", max_digits=15, decimal_places=2, default=0)
    amount_tax = models.DecimalField("Total Impuestos", max_digits=15, decimal_places=2, default=0)
    amount_total = models.DecimalField("Total", max_digits=15, decimal_places=2, default=0)
    notes = models.TextField("Términos y Condiciones", null=True, blank=True)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "purchase_order"
        default_permissions = ()
        verbose_name = "Orden de Compra"
        verbose_name_plural = "Órdenes de Compra"

    def __str__(self):
        return self.name



class PurchaseOrderLine(models.Model):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='order_lines')
    product = models.ForeignKey(ProductProduct, on_delete=models.CASCADE)
    name = models.TextField("Descripción")
    product_qty = models.DecimalField("Cantidad", max_digits=15, decimal_places=2,
                                      validators=[MinValueValidator(Decimal('0.01'))])
    product_uom = models.CharField("Unidad de Medida", max_length=255, default='u')
    price_unit = models.DecimalField("Precio Unitario", max_digits=15, decimal_places=2)
    price_subtotal = models.DecimalField("Subtotal", max_digits=15, decimal_places=2)
    price_tax = models.DecimalField("Impuestos", max_digits=15, decimal_places=2, default=0)
    price_total = models.DecimalField("Total", max_digits=15, decimal_places=2)
    date_planned = models.DateTimeField("Fecha Prevista")
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "purchase_order_line"
        default_permissions = ()


class AccountJournal(models.Model):
    name = models.CharField("Nombre", max_length=255)
    code = models.CharField("Código", max_length=5)
    type = models.CharField("Tipo", max_length=255, choices=[
        ('sale', 'Ventas'),
        ('purchase', 'Compras'),
        ('cash', 'Efectivo'),
        ('bank', 'Banco'),
        ('general', 'General')
    ])
    empresa = models.ForeignKey(Empresas, on_delete=models.CASCADE)
    default_account = models.ForeignKey('AccountAccount', on_delete=models.SET_NULL, null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = "account_journal"
        default_permissions = ()
        verbose_name = "Diario Contable"
        verbose_name_plural = "Diarios Contables"

    def __str__(self):
        return f"{self.name} ({self.code})"


class AccountAccount(models.Model):
    name = models.CharField("Nombre", max_length=255)
    code = models.CharField("Código", max_length=64)
    account_type = models.CharField("Tipo de Cuenta", max_length=255)
    empresa = models.ForeignKey(Empresas, on_delete=models.CASCADE)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = "account_account"
        default_permissions = ()
        verbose_name = "Cuenta Contable"
        verbose_name_plural = "Cuentas Contables"

    def __str__(self):
        return f"{self.code} - {self.name}"


class AccountTax(models.Model):
    name = models.CharField("Nombre", max_length=255)
    amount = models.DecimalField("Tasa", max_digits=10, decimal_places=4)
    amount_type = models.CharField("Tipo de Tasa", max_length=255, default='percent',
                                   choices=[('percent', 'Porcentaje'), ('fixed', 'Fijo')])
    type_tax_use = models.CharField("Tipo", max_length=255, choices=[
        ('sale', 'Ventas'),
        ('purchase', 'Compras'),
        ('none', 'Ninguno')
    ])
    active = models.BooleanField(default=True)
    company = models.ForeignKey(Empresas, on_delete=models.CASCADE)
    account = models.ForeignKey(AccountAccount, on_delete=models.CASCADE,
                                related_name='tax_account')
    refund_account = models.ForeignKey(AccountAccount, on_delete=models.CASCADE,
                                       related_name='tax_refund_account', null=True, blank=True)

    class Meta:
        db_table = "account_tax"
        default_permissions = ()
        verbose_name = "Impuesto"
        verbose_name_plural = "Impuestos"

    def __str__(self):
        return f"{self.name} ({self.amount}%)"


class AccountMove(models.Model):
    sequence = models.ForeignKey(Sequence, on_delete=models.PROTECT, null=True, blank=True)
    timbrado = models.ForeignKey(Timbrado, verbose_name="Timbrado",
                               on_delete=models.PROTECT, null=True, blank=True)
    establishment = models.ForeignKey(Establishment, verbose_name="Establecimiento",
                                    on_delete=models.PROTECT, null=True, blank=True)
    payment_term = models.ForeignKey(PaymentTerm, verbose_name="Condición de Pago",
                                   on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField("Número", max_length=255)
    partner = models.ForeignKey(Partners, on_delete=models.CASCADE)
    partner_shipping = models.ForeignKey(Direcciones, on_delete=models.SET_NULL, null=True, blank=True)
    invoice_date = models.DateField("Fecha de Factura")
    date = models.DateField("Fecha Contable")
    empresa = models.ForeignKey(Empresas, on_delete=models.CASCADE)
    journal = models.ForeignKey(AccountJournal, on_delete=models.CASCADE)
    state = models.CharField("Estado", max_length=255, choices=ESTADO_FACTURA, default='draft')
    move_type = models.CharField("Tipo", max_length=255, choices=TIPO_FACTURA)
    amount_untaxed = models.DecimalField("Base Imponible", max_digits=15, decimal_places=2, default=0)
    amount_tax = models.DecimalField("Total Impuestos", max_digits=15, decimal_places=2, default=0)
    amount_total = models.DecimalField("Total", max_digits=15, decimal_places=2, default=0)
    amount_residual = models.DecimalField("Saldo Pendiente", max_digits=15, decimal_places=2, default=0)
    ref = models.CharField("Referencia", max_length=255, null=True, blank=True)
    payment_reference = models.CharField("Referencia de Pago", max_length=255, null=True, blank=True)
    invoice_origin = models.CharField("Origen", max_length=255, null=True, blank=True)
    narration = models.TextField("Narración", null=True, blank=True)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "account_move"
        default_permissions = ()
        verbose_name = "Factura"
        verbose_name_plural = "Facturas"

    def __str__(self):
        return self.name


class AccountMoveLine(models.Model):
    move = models.ForeignKey(AccountMove, on_delete=models.CASCADE, related_name='invoice_lines')
    product = models.ForeignKey(ProductProduct, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.TextField("Descripción")
    quantity = models.DecimalField("Cantidad", max_digits=15, decimal_places=2,
                                   validators=[MinValueValidator(Decimal('0.01'))])
    price_unit = models.DecimalField("Precio Unitario", max_digits=15, decimal_places=2)
    discount = models.DecimalField("Descuento (%)", max_digits=15, decimal_places=2, default=0)
    price_subtotal = models.DecimalField("Subtotal", max_digits=15, decimal_places=2)
    tax = models.ManyToManyField(AccountTax, blank=True)
    account = models.ForeignKey(AccountAccount, on_delete=models.CASCADE)
    debit = models.DecimalField("Débito", max_digits=15, decimal_places=2, default=0)
    credit = models.DecimalField("Crédito", max_digits=15, decimal_places=2, default=0)
    balance = models.DecimalField("Saldo", max_digits=15, decimal_places=2, default=0)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "account_move_line"
        default_permissions = ()


class StockPicking(models.Model):
    name = models.CharField("Referencia", max_length=255)
    partner = models.ForeignKey(Partners, on_delete=models.CASCADE)
    sequence = models.ForeignKey(Sequence, on_delete=models.PROTECT, null=True, blank=True)
    partner_shipping = models.ForeignKey(Direcciones, on_delete=models.SET_NULL, null=True, blank=True)
    date = models.DateTimeField("Fecha Programada")
    date_done = models.DateTimeField("Fecha Realizada", null=True, blank=True)
    empresa = models.ForeignKey(Empresas, on_delete=models.CASCADE)
    state = models.CharField("Estado", max_length=255, choices=ESTADO_PEDIDO, default='draft')
    picking_type = models.CharField("Tipo de Operación", max_length=255, choices=[
        ('incoming', 'Recepciones'),
        ('outgoing', 'Entregas'),
        ('internal', 'Transferencias Internas')
    ])
    origin = models.CharField("Origen", max_length=255, null=True, blank=True)
    move_type = models.CharField("Tipo de Movimiento", max_length=255, default='direct')
    note = models.TextField("Notas", null=True, blank=True)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "stock_picking"
        default_permissions = ()
        verbose_name = "Albarán"
        verbose_name_plural = "Albaranes"

    def __str__(self):
        return self.name


class StockMove(models.Model):
    name = models.CharField("Descripción", max_length=255)
    product = models.ForeignKey(ProductProduct, on_delete=models.CASCADE)
    product_uom_qty = models.DecimalField("Cantidad", max_digits=15, decimal_places=2)
    product_uom = models.CharField("Unidad de Medida", max_length=255, default='u')
    quantity_done = models.DecimalField("Cantidad Hecha", max_digits=15, decimal_places=2, default=0)
    picking = models.ForeignKey(StockPicking, on_delete=models.CASCADE, related_name='move_lines')
    state = models.CharField("Estado", max_length=255, choices=ESTADO_PEDIDO, default='draft')
    reference = models.CharField("Referencia", max_length=255, null=True, blank=True)
    origin = models.CharField("Origen", max_length=255, null=True, blank=True)
    create_uid = models.IntegerField(null=True)
    write_uid = models.IntegerField(null=True)
    create_date = models.DateTimeField(null=True)
    write_date = models.DateTimeField(null=True)

    class Meta:
        db_table = "stock_move"
        default_permissions = ()


class ProductPricelist(models.Model):
    name = models.CharField(verbose_name="Nombre", max_length=255)
    active = models.BooleanField(default=True)
    currency = models.ForeignKey(Currency, on_delete=models.CASCADE, related_name='pricelists')
    empresa = models.ForeignKey(Empresas, on_delete=models.CASCADE)

    class Meta:
        db_table = "product_pricelist"
        default_permissions = ()
        verbose_name = "Lista de Precios"
        verbose_name_plural = "Listas de Precios"

    def __str__(self):
        return self.name


class ProductPricelistItem(models.Model):
    pricelist = models.ForeignKey(ProductPricelist, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(ProductProduct, on_delete=models.CASCADE)
    min_quantity = models.DecimalField("Cantidad Mínima", max_digits=15, decimal_places=2, default=0)
    fixed_price = models.DecimalField("Precio Fijo", max_digits=15, decimal_places=2)
    date_start = models.DateField("Fecha Inicio", null=True, blank=True)
    date_end = models.DateField("Fecha Fin", null=True, blank=True)

    class Meta:
        db_table = "product_pricelist_item"
        default_permissions = ()