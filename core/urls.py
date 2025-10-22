from django.urls import path, include
from rest_framework import routers

from core.views import CustomersUpdateView, CustomersCreateView, CustomersDeleteView
from core.viewsets import PartnersViewSet, DireccionesViewSet, DatosPartnersPorEmpresaViewSet

router = routers.DefaultRouter()

router.register(r'partners', PartnersViewSet)
router.register(r'direcciones', DireccionesViewSet, basename='direcciones')
router.register(r'datos-empresas', DatosPartnersPorEmpresaViewSet, basename='datos-empresas')


urlpatterns = [
    path("api/", include(router.urls)),

    # URLs falsas para resolver el error Reverse for 'CustomersUpdate'
    path('customers/update/<int:pk>/', CustomersUpdateView.as_view(), name='CustomersUpdate'),
    path('customers/create/', CustomersCreateView.as_view(), name='CustomersCreate'),
    path('customers/delete/<int:pk>/', CustomersDeleteView.as_view(), name='CustomersDelete'),

    # También puedes agregar una URL para listar si es necesaria
    path('customers/', CustomersCreateView.as_view(), name='CustomersList'),  # Reutilizando la vista para listar
]