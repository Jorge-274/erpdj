from django.shortcuts import render
from django.http import JsonResponse
from django.views import View
from django.shortcuts import get_object_or_404


def dashboard(request):
    return render(request, 'dashboard.html')

def home(request):
    return render(request, 'home.html')



# Vistas falsas para CustomersUpdate y CustomersCreate
class CustomersUpdateView(View):
    """Vista falsa para actualizar partners - resuelve el error Reverse for 'CustomersUpdate'"""

    def get(self, request, pk):
        """Vista GET para editar partner"""
        return JsonResponse({
            'success': True,
            'message': f'Vista de edición para partner ID: {pk} (DEMO)',
            'action': 'update',
            'method': 'GET',
            'partner_id': pk,
            'data': {
                'name1': 'Partner Demo',
                'fiscal_code': '123456789',
                'email': 'demo@example.com'
            }
        })

    def post(self, request, pk):
        """Vista POST para actualizar partner"""
        return JsonResponse({
            'success': True,
            'message': f'Partner {pk} actualizado exitosamente (DEMO)',
            'action': 'update',
            'method': 'POST',
            'partner_id': pk,
            'data': {
                'id': pk,
                'name1': request.POST.get('name1', 'Partner Actualizado'),
                'fiscal_code': request.POST.get('fiscal_code', '123456789'),
                'email': request.POST.get('email', 'updated@example.com')
            }
        })


class CustomersCreateView(View):
    """Vista falsa para crear nuevos partners"""

    def get(self, request):
        """Vista GET para crear partner"""
        return JsonResponse({
            'success': True,
            'message': 'Vista de creación de partner (DEMO)',
            'action': 'create',
            'method': 'GET'
        })

    def post(self, request):
        """Vista POST para crear partner"""
        return JsonResponse({
            'success': True,
            'message': 'Partner creado exitosamente (DEMO)',
            'action': 'create',
            'method': 'POST',
            'data': {
                'id': 999,
                'name1': request.POST.get('name1', 'Nuevo Partner'),
                'fiscal_code': request.POST.get('fiscal_code', '987654321'),
                'email': request.POST.get('email', 'new@example.com')
            }
        })


class CustomersDeleteView(View):
    """Vista falsa para eliminar partners"""

    def get(self, request, pk):
        """Vista GET para confirmar eliminación"""
        return JsonResponse({
            'success': True,
            'message': f'Confirmar eliminación del partner ID: {pk} (DEMO)',
            'action': 'delete_confirmation',
            'method': 'GET',
            'partner_id': pk
        })

    def post(self, request, pk):
        """Vista POST para eliminar partner"""
        return JsonResponse({
            'success': True,
            'message': f'Partner {pk} eliminado exitosamente (DEMO)',
            'action': 'delete',
            'method': 'POST',
            'partner_id': pk
        })

