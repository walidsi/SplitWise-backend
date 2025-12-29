from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_nested import routers
from .views import BillViewSet, ParticipantViewSet, BillItemViewSet, ItemSplitViewSet

# Main router
router = DefaultRouter()
router.register(r'bills', BillViewSet, basename='bill')

# Nested router for bill-related resources
bills_router = routers.NestedDefaultRouter(router, r'bills', lookup='bill')
bills_router.register(r'participants', ParticipantViewSet, basename='bill-participants')
bills_router.register(r'items', BillItemViewSet, basename='bill-items')

# Nested router for item splits
items_router = routers.NestedDefaultRouter(bills_router, r'items', lookup='item')
items_router.register(r'splits', ItemSplitViewSet, basename='item-splits')

urlpatterns = [
    path('', include(router.urls)),
    path('', include(bills_router.urls)),
    path('', include(items_router.urls)),
]
