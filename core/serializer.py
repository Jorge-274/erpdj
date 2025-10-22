from rest_framework import serializers
from django.urls import reverse

from core.models import Partners, Direcciones, DatosPartnersPorEmpresa


class DireccionesSerializer(serializers.ModelSerializer):
    ciudad_nombre = serializers.CharField(source='ciudad.nombre', read_only=True)

    class Meta:
        model = Direcciones
        fields = ['id', 'name1', 'name2', 'address', 'ciudad', 'ciudad_nombre',
                  'distancia', 'is_active', 'email', 'created_at', 'created_by']
        read_only_fields = ['created_at', 'created_by']


class DatosPartnersPorEmpresaSerializer(serializers.ModelSerializer):
    empresa_nombre = serializers.CharField(source='empresa.nombre', read_only=True)

    class Meta:
        model = DatosPartnersPorEmpresa
        fields = ['id', 'empresa', 'empresa_nombre', 'bank_credit_limit',
                  'credit_limit', 'total_facturado', 'created_at', 'created_by']
        read_only_fields = ['created_at', 'created_by']


class PartnerSerializer(serializers.ModelSerializer):
    # Campos de solo lectura para listado
    created_by = serializers.SerializerMethodField()
    estado = serializers.SerializerMethodField()
    acciones = serializers.SerializerMethodField()
    ciudad_nombre = serializers.SerializerMethodField()
    country_nombre = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(format="%d/%m/%Y %H:%M:%S", read_only=True)
    comercial_asignado = serializers.SerializerMethodField()

    # Campos para relaciones (lectura/escritura)
    direcciones = DireccionesSerializer(many=True, read_only=True)
    datos_empresas = DatosPartnersPorEmpresaSerializer(many=True, read_only=True)

    # Campos para creación/actualización
    direcciones_data = DireccionesSerializer(many=True, write_only=True, required=False)
    datos_empresas_data = DatosPartnersPorEmpresaSerializer(many=True, write_only=True, required=False)

    class Meta:
        model = Partners
        fields = [
            # Información básica
            "id", "name1", "name2", "tipo_documento", "nro_documento",
            "fiscal_code", "phone", "mobile", "email", "address", "address2",

            # Ubicación
            "country", "departamento", "distrito", "ciudad", "barrio",
            "country_nombre", "ciudad_nombre",

            # Estados y flags
            "contribuyente", "facturacion_diferida", "comercial", "is_active",

            # Campos calculados/metodos
            "created_by", "created_at", "estado", "acciones", "comercial_asignado",

            # Relaciones
            "direcciones", "datos_empresas", "direcciones_data", "datos_empresas_data"
        ]
        read_only_fields = ['created_at', 'created_by']
        extra_kwargs = {
            'fiscal_code': {'required': True},
            'name1': {'required': True}
        }

    def get_comercial_asignado(self, obj):
        """Devuelve el nombre del comercial asignado basado en el valor numérico."""
        if obj.comercial:
            # Si tienes CHOICES_COMERCIAL definido en algún lugar
            try:
                from .models import CHOICES_COMERCIAL  # Ajusta la importación según sea necesario
                for value, label in CHOICES_COMERCIAL:
                    if value == obj.comercial:
                        return label
            except (ImportError, AttributeError):
                pass
            return obj.comercial
        return None


    def get_ciudad_nombre(self, obj):
        """Devuelve el nombre de la ciudad o None si no existe."""
        return obj.ciudad.nombre if obj.ciudad else None

    def get_country_nombre(self, obj):
        """Devuelve el nombre del país si existe."""
        return str(obj.country) if obj.country else None

    def get_created_by(self, obj):
        """Devuelve el nombre completo del creador o una cadena vacía si no existe."""
        if obj.created_by:
            return f"{obj.created_by.first_name} {obj.created_by.last_name}".strip()
        return ""

    def get_estado(self, obj):
        """Retorna 'Activo' o 'Inactivo' según el estado del objeto."""
        return "Activo" if obj.is_active else "Inactivo"

    def get_acciones(self, obj):
        """Genera botones de acciones para la interfaz."""
        update_url = reverse('CustomersUpdate', kwargs={'pk': obj.pk})
        delete_url = reverse('CustomersDelete', kwargs={'pk': obj.pk})
        return f'''
            <a href="{update_url}" class="btn btn-warning btn-sm">Editar</a>
            <a href="{delete_url}" class="btn btn-danger btn-sm">Eliminar</a>
        '''

    def create(self, validated_data):
        """Crea un nuevo partner con sus relaciones."""
        direcciones_data = validated_data.pop('direcciones_data', [])
        datos_empresas_data = validated_data.pop('datos_empresas_data', [])

        # Crear el partner
        partner = Partners.objects.create(**validated_data)

        # Crear direcciones relacionadas
        for direccion_data in direcciones_data:
            Direcciones.objects.create(partner=partner, **direccion_data)

        # Crear datos por empresa relacionados
        for datos_empresa_data in datos_empresas_data:
            DatosPartnersPorEmpresa.objects.create(partner=partner, **datos_empresa_data)

        return partner

    def update(self, instance, validated_data):
        """Actualiza un partner existente y sus relaciones."""
        direcciones_data = validated_data.pop('direcciones_data', None)
        datos_empresas_data = validated_data.pop('datos_empresas_data', None)

        # Actualizar campos del partner
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Actualizar direcciones si se proporcionan
        if direcciones_data is not None:
            # Eliminar direcciones existentes y crear nuevas
            instance.direcciones.all().delete()
            for direccion_data in direcciones_data:
                Direcciones.objects.create(partner=instance, **direccion_data)

        # Actualizar datos por empresa si se proporcionan
        if datos_empresas_data is not None:
            # Eliminar datos existentes y crear nuevos
            instance.datos_empresas.all().delete()
            for datos_empresa_data in datos_empresas_data:
                DatosPartnersPorEmpresa.objects.create(partner=instance, **datos_empresa_data)

        return instance


# Serializer simplificado para listados (solo lectura)
class PartnerListSerializer(serializers.ModelSerializer):
    created_by = serializers.SerializerMethodField()
    estado = serializers.SerializerMethodField()
    ciudad_nombre = serializers.CharField(source='ciudad.nombre', read_only=True)
    country_nombre = serializers.CharField(source='country.name', read_only=True)
    acciones = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(format="%d/%m/%Y %H:%M:%S", read_only=True)

    class Meta:
        model = Partners
        fields = [
            "id", "name1", "name2", "fiscal_code", "phone", "email",
            "country_nombre", "ciudad_nombre", "created_by", "created_at",
            "estado", "acciones"
        ]

    def get_created_by(self, obj):
        if obj.created_by:
            return f"{obj.created_by.first_name} {obj.created_by.last_name}".strip()
        return ""

    def get_estado(self, obj):
        return "Activo" if obj.is_active else "Inactivo"

    def get_acciones(self, obj):
        update_url = reverse('CustomersUpdate', kwargs={'pk': obj.pk})
        delete_url = reverse('CustomersDelete', kwargs={'pk': obj.pk})
        return f'''
            <a href="{update_url}" class="btn btn-warning btn-sm">Editar</a>
            <a href="{delete_url}" class="btn btn-danger btn-sm">Eliminar</a>
        '''
