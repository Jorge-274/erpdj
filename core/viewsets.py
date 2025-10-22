from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response
from django.db.models import Q
from rest_framework import viewsets, status
from django_filters import rest_framework as filters
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import SessionAuthentication, TokenAuthentication

from core.models import Partners, Direcciones, DatosPartnersPorEmpresa, CHOICES_DOCUMENTO

from core.serializer import PartnerSerializer, PartnerListSerializer, DireccionesSerializer, \
    DatosPartnersPorEmpresaSerializer


class CustomPagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 5000


class PartnersFilter(filters.FilterSet):
    fiscal_code = filters.CharFilter(lookup_expr='icontains')
    name1 = filters.CharFilter(lookup_expr='icontains')
    name2 = filters.CharFilter(lookup_expr='icontains')
    nro_documento = filters.CharFilter(lookup_expr='icontains')
    phone = filters.CharFilter(lookup_expr='icontains')
    email = filters.CharFilter(lookup_expr='icontains')
    tipo_documento = filters.ChoiceFilter(choices=[(None, '-----------------------')] + list(CHOICES_DOCUMENTO))
    IsActive = filters.BooleanFilter()

    class Meta:
        model = Partners
        fields = [
            'fiscal_code', 'name1', 'name2', 'nro_documento', 'phone',
            'email', 'tipo_documento', 'IsActive', 'country', 'ciudad'
        ]


class PartnersViewSet(viewsets.ModelViewSet):
    authentication_classes = [SessionAuthentication, TokenAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Partners.objects.select_related(
        "country", "departamento", "distrito", "ciudad", "barrio"
    ).prefetch_related(
        "direcciones_partners"
    ).all()
    filter_backends = (filters.DjangoFilterBackend,)
    filterset_class = PartnersFilter
    pagination_class = CustomPagination

    def get_serializer_class(self):
        """Usa diferentes serializers según la acción"""
        if self.action == 'list':
            return PartnerListSerializer
        return PartnerSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        # Búsqueda general (para DataTables)
        search_value = self.request.query_params.get("search[value]", "").strip()

        if search_value:
            filters = Q(name1__icontains=search_value) | \
                      Q(name2__icontains=search_value) | \
                      Q(fiscal_code__icontains=search_value) | \
                      Q(nro_documento__icontains=search_value) | \
                      Q(address__icontains=search_value) | \
                      Q(phone__icontains=search_value) | \
                      Q(mobile__icontains=search_value) | \
                      Q(email__icontains=search_value) | \
                      Q(comercial__icontains=search_value)
            queryset = queryset.filter(filters)

        # Aplicar ordenamiento
        order_column_index = self.request.GET.get('order[0][column]', None)
        order_dir = self.request.GET.get('order[0][dir]', 'asc')

        column_map = {
            "id": "id",
            "name1": "name1",
            "name2": "name2",
            "nro_documento": "nro_documento",
            "fiscal_code": "fiscal_code",
            "phone": "phone",
            "email": "email",
            "address": "address",
            "country": "country__name",
            "ciudad": "ciudad__nombre",
            "comercial": "comercial",
            "created_by": "created_by__first_name",
            "created_at": "created_at",
            "estado": "IsActive"
        }

        # Obtener la columna real a ordenar
        order_column = column_map.get(
            self.request.GET.get(f'columns[{order_column_index}][data]', ''),
            'id'
        )

        # Aplicar la dirección de ordenación
        if order_dir == 'desc':
            order_column = f'-{order_column}'

        # Aplicar ordenamiento con 'id' como campo secundario si no es el principal
        if order_column.lstrip('-') != 'id':
            secondary_order = 'id' if not order_column.startswith('-') else '-id'
            queryset = queryset.order_by(order_column, secondary_order)
        else:
            queryset = queryset.order_by(order_column)

        return queryset

    def list(self, request, *args, **kwargs):
        # Obtener el queryset filtrado
        queryset = self.filter_queryset(self.get_queryset())

        # Contar total de registros antes de paginación
        records_total = Partners.objects.count()  # Total sin filtros
        records_filtered = queryset.count()  # Total con filtros aplicados

        # Paginación para DataTables
        start = int(request.query_params.get('start', 0))
        length = int(request.query_params.get('length', self.pagination_class.default_limit))

        # Limitar el máximo de registros por petición
        length = min(length, self.pagination_class.max_limit)

        queryset = queryset[start:start + length]

        # Serialización
        serializer = self.get_serializer(queryset, many=True)

        return Response({
            'draw': int(request.query_params.get('draw', 0)),
            'recordsTotal': records_total,
            'recordsFiltered': records_filtered,
            'data': serializer.data  # Cambiado a 'data' para seguir estándar DataTables
        })

    def create(self, request, *args, **kwargs):
        """Crear un nuevo partner con relaciones"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            self.perform_create(serializer)
            return Response({
                'success': True,
                'message': 'Partner creado exitosamente',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({
                'success': False,
                'message': f'Error al crear partner: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        """Actualizar un partner existente"""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)

        try:
            self.perform_update(serializer)
            return Response({
                'success': True,
                'message': 'Partner actualizado exitosamente',
                'data': serializer.data
            })
        except Exception as e:
            return Response({
                'success': False,
                'message': f'Error al actualizar partner: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, *args, **kwargs):
        """Eliminar un partner (soft delete si está implementado)"""
        instance = self.get_object()

        try:
            # Si tienes soft delete, usa instance.soft_delete() en lugar de delete()
            self.perform_destroy(instance)
            return Response({
                'success': True,
                'message': 'Partner eliminado exitosamente'
            }, status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response({
                'success': False,
                'message': f'Error al eliminar partner: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['get'])
    def direcciones(self, request, pk=None):
        """Obtener direcciones de un partner específico"""
        partner = self.get_object()
        direcciones = partner.direcciones.all()
        serializer = DireccionesSerializer(direcciones, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def datos_empresas(self, request, pk=None):
        """Obtener datos por empresa de un partner específico"""
        partner = self.get_object()
        datos_empresas = partner.datos_empresas.all()
        serializer = DatosPartnersPorEmpresaSerializer(datos_empresas, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def agregar_direccion(self, request, pk=None):
        """Agregar una dirección a un partner"""
        partner = self.get_object()
        serializer = DireccionesSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(partner=partner)
            return Response({
                'success': True,
                'message': 'Dirección agregada exitosamente',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            'success': False,
            'message': 'Error al agregar dirección',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def agregar_datos_empresa(self, request, pk=None):
        """Agregar datos por empresa a un partner"""
        partner = self.get_object()
        serializer = DatosPartnersPorEmpresaSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(partner=partner)
            return Response({
                'success': True,
                'message': 'Datos de empresa agregados exitosamente',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            'success': False,
            'message': 'Error al agregar datos de empresa',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


# ViewSet para Direcciones
class DireccionesViewSet(viewsets.ModelViewSet):
    authentication_classes = [SessionAuthentication, TokenAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Direcciones.objects.select_related('partner', 'ciudad').all()
    serializer_class = DireccionesSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = super().get_queryset()

        # Filtrar por partner si se proporciona
        partner_id = self.request.query_params.get('partner_id')
        if partner_id:
            queryset = queryset.filter(partner_id=partner_id)

        return queryset


# ViewSet para DatosPartnersPorEmpresa
class DatosPartnersPorEmpresaViewSet(viewsets.ModelViewSet):
    authentication_classes = [SessionAuthentication, TokenAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = DatosPartnersPorEmpresa.objects.select_related('partner', 'empresa').all()
    serializer_class = DatosPartnersPorEmpresaSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = super().get_queryset()

        # Filtrar por partner si se proporciona
        partner_id = self.request.query_params.get('partner_id')
        if partner_id:
            queryset = queryset.filter(partner_id=partner_id)

        # Filtrar por empresa si se proporciona
        empresa_id = self.request.query_params.get('empresa_id')
        if empresa_id:
            queryset = queryset.filter(empresa_id=empresa_id)

        return queryset