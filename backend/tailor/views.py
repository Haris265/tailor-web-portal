from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.response import Response

from .models import CatalogItem, Customer, Measurement, Order
from .serializers import (
    CatalogItemSerializer,
    CustomerSerializer,
    MeasurementSerializer,
    OrderSerializer,
)


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.select_related("measurement").all()
    serializer_class = CustomerSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(serial_number__icontains=search)
                | Q(phone__icontains=search)
            )
        return queryset


class MeasurementViewSet(viewsets.ModelViewSet):
    queryset = Measurement.objects.select_related("customer").all()
    serializer_class = MeasurementSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        customer_id = self.request.query_params.get("customer")
        if customer_id:
            queryset = queryset.filter(customer_id=customer_id)
        return queryset


class OrderViewSet(viewsets.ModelViewSet):
    queryset = (
        Order.objects.select_related("customer", "measurement")
        .prefetch_related("items")
        .all()
    )
    serializer_class = OrderSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        customer_id = self.request.query_params.get("customer")
        order_status = self.request.query_params.get("status")
        if customer_id:
            queryset = queryset.filter(customer_id=customer_id)
        if order_status:
            queryset = queryset.filter(status=order_status)
        return queryset


class CatalogItemViewSet(viewsets.ModelViewSet):
    queryset = CatalogItem.objects.all()
    serializer_class = CatalogItemSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        active = self.request.query_params.get("active")
        if active in ("1", "true", "True"):
            queryset = queryset.filter(is_active=True)
        return queryset

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        return Response(status=status.HTTP_204_NO_CONTENT)
