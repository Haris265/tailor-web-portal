from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import (
    CatalogItem,
    Customer,
    Measurement,
    Order,
    OrderItem,
    Supplier,
    SupplierPayment,
    SupplierSuitEntry,
)
from .serializers import (
    CatalogItemSerializer,
    CustomerSerializer,
    MeasurementSerializer,
    OrderSerializer,
    SupplierPaymentSerializer,
    SupplierSerializer,
    SupplierSuitEntrySerializer,
)


def _money(value):
    return str((value or Decimal("0.00")).quantize(Decimal("0.01")))


def _parse_date_or_400(value):
    parsed = parse_date((value or "").strip())
    if parsed is None:
        raise ValidationError({"detail": "Invalid date, use YYYY-MM-DD."})
    return parsed


def _apply_date_filters(queryset, params, field="date"):
    exact = (params.get("date") or "").strip()
    start = (params.get("from") or "").strip()
    end = (params.get("to") or "").strip()
    if exact:
        queryset = queryset.filter(**{field: _parse_date_or_400(exact)})
    if start:
        queryset = queryset.filter(**{f"{field}__gte": _parse_date_or_400(start)})
    if end:
        queryset = queryset.filter(**{f"{field}__lte": _parse_date_or_400(end)})
    return queryset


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


class SupplierViewSet(viewsets.ModelViewSet):
    queryset = Supplier.objects.prefetch_related("rates").all()
    serializer_class = SupplierSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        search = self.request.query_params.get("search", "").strip()
        supplier_type = self.request.query_params.get("type", "").strip()
        active = self.request.query_params.get("active")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(serial_number__icontains=search)
                | Q(phone__icontains=search)
            )
        if supplier_type:
            queryset = queryset.filter(supplier_type=supplier_type)
        if active in ("1", "true", "True"):
            queryset = queryset.filter(is_active=True)
        return queryset

    def _payment_totals(self, start=None, end=None):
        payments = SupplierPayment.objects.all()
        suits = SupplierSuitEntry.objects.all()
        if start is not None and end is not None:
            payments = payments.filter(date__range=(start, end))
            suits = suits.filter(date__range=(start, end))
        paid = dict(
            payments.values("supplier_id")
            .annotate(total=Sum("amount"))
            .values_list("supplier_id", "total")
        )
        suit_rows = {
            row["supplier_id"]: row
            for row in suits.values("supplier_id").annotate(
                qty=Sum("qty"), value=Sum("amount")
            )
        }
        return paid, suit_rows

    @action(detail=False, methods=["get"], url_path="weekly-summary")
    def weekly_summary(self, request):
        raw_start = (request.query_params.get("week_start") or "").strip()
        if raw_start:
            week_start = _parse_date_or_400(raw_start)
        else:
            today = timezone.localdate()
            week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)

        paid, suit_rows = self._payment_totals(week_start, week_end)
        all_paid, all_suit_rows = self._payment_totals()

        rows = []
        totals_paid = Decimal("0.00")
        totals_suits_value = Decimal("0.00")
        totals_suits_qty = Decimal("0")

        for supplier in self.get_queryset():
            paid_amount = paid.get(supplier.id) or Decimal("0.00")
            suit_row = suit_rows.get(supplier.id, {})
            suits_qty = suit_row.get("qty") or Decimal("0.00")
            suits_value = suit_row.get("value") or Decimal("0.00")
            balance = paid_amount - suits_value
            payable = suits_value - paid_amount
            if payable < 0:
                payable = Decimal("0.00")
            all_time_balance = (
                all_paid.get(supplier.id) or Decimal("0.00")
            ) - (all_suit_rows.get(supplier.id, {}).get("value") or Decimal("0.00"))

            totals_paid += paid_amount
            totals_suits_value += suits_value
            totals_suits_qty += suits_qty

            rows.append(
                {
                    "supplier_id": supplier.id,
                    "serial_number": supplier.serial_number,
                    "name": supplier.name,
                    "supplier_type": supplier.supplier_type,
                    "suits_qty": float(suits_qty),
                    "suits_value": _money(suits_value),
                    "paid": _money(paid_amount),
                    "balance": _money(balance),
                    "payable": _money(payable),
                    "all_time_balance": _money(all_time_balance),
                }
            )

        return Response(
            {
                "week_start": week_start.isoformat(),
                "week_end": week_end.isoformat(),
                "suppliers": rows,
                "totals": {
                    "suits_qty": float(totals_suits_qty),
                    "suits_value": _money(totals_suits_value),
                    "paid": _money(totals_paid),
                    "balance": _money(totals_paid - totals_suits_value),
                },
            }
        )

    @action(detail=False, methods=["get"], url_path="daily-summary")
    def daily_summary(self, request):
        raw_date = (request.query_params.get("date") or "").strip()
        day = _parse_date_or_400(raw_date) if raw_date else timezone.localdate()

        payment_rows = {
            row["supplier_id"]: row
            for row in SupplierPayment.objects.filter(date=day)
            .values("supplier_id")
            .annotate(total=Sum("amount"), count=Count("id"))
        }
        suit_rows = {
            row["supplier_id"]: row
            for row in SupplierSuitEntry.objects.filter(date=day)
            .values("supplier_id")
            .annotate(qty=Sum("qty"), value=Sum("amount"))
        }

        supplier_ids = set(payment_rows) | set(suit_rows)
        suppliers = {s.id: s for s in Supplier.objects.filter(id__in=supplier_ids)}

        rows = []
        total_paid = Decimal("0.00")
        total_suits_value = Decimal("0.00")
        total_suits_qty = Decimal("0")

        for supplier_id in sorted(supplier_ids):
            supplier = suppliers.get(supplier_id)
            if supplier is None:
                continue
            payment_row = payment_rows.get(supplier_id, {})
            suit_row = suit_rows.get(supplier_id, {})
            paid_amount = payment_row.get("total") or Decimal("0.00")
            suits_value = suit_row.get("value") or Decimal("0.00")
            suits_qty = suit_row.get("qty") or Decimal("0.00")

            total_paid += paid_amount
            total_suits_value += suits_value
            total_suits_qty += suits_qty

            rows.append(
                {
                    "supplier_id": supplier.id,
                    "serial_number": supplier.serial_number,
                    "name": supplier.name,
                    "supplier_type": supplier.supplier_type,
                    "payments_total": _money(paid_amount),
                    "payments_count": payment_row.get("count") or 0,
                    "suits_qty": float(suits_qty),
                    "suits_value": _money(suits_value),
                }
            )

        return Response(
            {
                "date": day.isoformat(),
                "suppliers": rows,
                "total_paid": _money(total_paid),
                "total_suits_qty": float(total_suits_qty),
                "total_suits_value": _money(total_suits_value),
            }
        )

    @action(detail=True, methods=["post"], url_path="collect-from-orders")
    def collect_from_orders(self, request, pk=None):
        supplier = self.get_object()
        raw_date = str((request.data or {}).get("date") or "").strip()
        entry_date = _parse_date_or_400(raw_date) if raw_date else None

        pending = (
            OrderItem.objects.select_related("order")
            .filter(supplier=supplier, supplier_suit_entry__isnull=True)
            .exclude(qty=0)
        )
        skipped = OrderItem.objects.filter(
            supplier=supplier, supplier_suit_entry__isnull=False
        ).count()

        created = 0
        with transaction.atomic():
            for item in pending:
                SupplierSuitEntry.objects.create(
                    supplier=supplier,
                    date=entry_date or item.order.booking_date,
                    item_type=item.item_type,
                    qty=item.qty,
                    rate=supplier.rate_for(item.item_type),
                    order_item=item,
                )
                created += 1

        return Response({"created": created, "skipped": skipped})


class SupplierPaymentViewSet(viewsets.ModelViewSet):
    queryset = SupplierPayment.objects.select_related("supplier").all()
    serializer_class = SupplierPaymentSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        supplier_id = self.request.query_params.get("supplier")
        if supplier_id:
            queryset = queryset.filter(supplier_id=supplier_id)
        return _apply_date_filters(queryset, self.request.query_params)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class SupplierSuitEntryViewSet(viewsets.ModelViewSet):
    queryset = SupplierSuitEntry.objects.select_related(
        "supplier", "order_item"
    ).all()
    serializer_class = SupplierSuitEntrySerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        supplier_id = self.request.query_params.get("supplier")
        item_type = self.request.query_params.get("item_type")
        if supplier_id:
            queryset = queryset.filter(supplier_id=supplier_id)
        if item_type:
            queryset = queryset.filter(item_type=item_type)
        return _apply_date_filters(queryset, self.request.query_params)
