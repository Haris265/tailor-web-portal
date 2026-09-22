from django.contrib import admin

from .models import (
    CatalogItem,
    Customer,
    Measurement,
    Order,
    OrderItem,
    OrderMeasurement,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class OrderMeasurementInline(admin.StackedInline):
    model = OrderMeasurement
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "name", "phone", "created_at")
    search_fields = ("serial_number", "name", "phone")
    readonly_fields = ("serial_number", "created_at")


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    list_display = (
        "customer",
        "length",
        "chest",
        "waist",
        "shoulder",
        "sleeve",
        "collar",
        "bottom_shalwar",
    )
    search_fields = ("customer__name", "customer__serial_number")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "sr_no",
        "order_number",
        "customer",
        "booking_date",
        "delivery_date",
        "total_amount",
        "advance_paid",
        "balance_due",
        "status",
    )
    list_filter = ("status",)
    search_fields = (
        "sr_no",
        "order_number",
        "customer__name",
        "customer__serial_number",
    )
    readonly_fields = ("order_number", "sr_no", "balance_due", "created_at")
    inlines = [OrderMeasurementInline, OrderItemInline]


@admin.register(OrderMeasurement)
class OrderMeasurementAdmin(admin.ModelAdmin):
    list_display = ("order", "length", "chest", "waist", "shoulder")
    search_fields = ("order__sr_no", "order__customer__name")


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "item_name", "item_type", "qty", "rate", "amount")
    list_filter = ("item_type",)


@admin.register(CatalogItem)
class CatalogItemAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "code",
        "default_rate",
        "sort_order",
        "is_active",
        "created_at",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    readonly_fields = ("code", "created_at")
    ordering = ("sort_order", "id")
