"""
URL configuration for Bill Split App.
"""
from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse


def health_check(request):
    """Health check endpoint for Cloud Run"""
    return JsonResponse({'status': 'healthy', 'service': 'billsplit-api'})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('billsplit.urls')),
    path('health/', health_check, name='health-check'),
]
