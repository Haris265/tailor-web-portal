from django.db.models import Count, Q, Sum
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Customer, Measurement, Order
from .serializers import OrderSerializer


class DashboardStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        date_from = request.query_params.get("from", "").strip()
        date_to = request.query_params.get("to", "").strip()

        orders = Order.objects.select_related("customer").all()
        if date_from:
            orders = orders.filter(booking_date__gte=date_from)
        if date_to:
            orders = orders.filter(booking_date__lte=date_to)

        aggregates = orders.aggregate(
            sales_total=Sum("total_amount"),
            advance_total=Sum("advance_paid"),
            balance_total=Sum("balance_due"),
            orders_pending=Count("id", filter=Q(status=Order.Status.PENDING)),
            orders_ready=Count("id", filter=Q(status=Order.Status.READY)),
            orders_delivered=Count("id", filter=Q(status=Order.Status.DELIVERED)),
        )

        recent = orders.order_by("-created_at")[:10]
        recent_data = OrderSerializer(recent, many=True).data

        return Response(
            {
                "customers_count": Customer.objects.count(),
                "measurements_count": Measurement.objects.count(),
                "orders_pending": aggregates["orders_pending"] or 0,
                "orders_ready": aggregates["orders_ready"] or 0,
                "orders_delivered": aggregates["orders_delivered"] or 0,
                "sales_total": str(aggregates["sales_total"] or "0.00"),
                "advance_total": str(aggregates["advance_total"] or "0.00"),
                "balance_total": str(aggregates["balance_total"] or "0.00"),
                "recent_orders": recent_data,
            }
        )
