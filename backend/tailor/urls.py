from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .analytics_views import DashboardStatsView
from .auth_views import LoginView, LogoutView, MeView
from .views import (
    CatalogItemViewSet,
    CustomerViewSet,
    MeasurementViewSet,
    OrderViewSet,
    SupplierPaymentViewSet,
    SupplierSuitEntryViewSet,
    SupplierViewSet,
)

router = DefaultRouter()
router.register(r"customers", CustomerViewSet, basename="customer")
router.register(r"measurements", MeasurementViewSet, basename="measurement")
router.register(r"orders", OrderViewSet, basename="order")
router.register(r"catalog-items", CatalogItemViewSet, basename="catalog-item")
router.register(r"suppliers", SupplierViewSet, basename="supplier")
router.register(
    r"supplier-payments", SupplierPaymentViewSet, basename="supplier-payment"
)
router.register(
    r"supplier-suit-entries", SupplierSuitEntryViewSet, basename="supplier-suit-entry"
)

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("dashboard/stats/", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("", include(router.urls)),
]
