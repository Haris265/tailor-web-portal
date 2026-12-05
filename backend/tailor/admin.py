from django.contrib import admin

from .models import (
    CatalogItem,
    Customer,
    Measurement,
    Order,
    OrderItem,
    OrderMeasurement,
    Supplier,
    SupplierPayment,
    SupplierRate,
    SupplierSuitEntry,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class OrderMeasurementInline(admin.StackedInline):
    model = OrderMeasurement
    extra = 0


class SupplierRateInline(admin.TabularInline):
    model = SupplierRate
    extra = 0


class SupplierPaymentInline(admin.TabularInline):
    model = SupplierPayment
    extra = 0


class SupplierSuitEntryInline(admin.TabularInline):
    model = SupplierSuitEntry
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
    list_display = ("order", "item_name", "item_type", "qty", "rate", "amount", "supplier")
    list_filter = ("item_type", "supplier")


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


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = (
        "serial_number",
        "name",
        "supplier_type",
        "default_rate_per_suit",
        "phone",
        "is_active",
    )
    list_filter = ("supplier_type", "is_active")
    search_fields = ("serial_number", "name", "phone")
    readonly_fields = ("serial_number", "created_at")
    inlines = [SupplierRateInline, SupplierPaymentInline, SupplierSuitEntryInline]


@admin.register(SupplierRate)
class SupplierRateAdmin(admin.ModelAdmin):
    list_display = ("supplier", "item_type", "rate")
    list_filter = ("item_type",)
    search_fields = ("supplier__name", "supplier__serial_number")


@admin.register(SupplierPayment)
class SupplierPaymentAdmin(admin.ModelAdmin):
    list_display = ("date", "supplier", "amount", "method", "created_by")
    list_filter = ("method",)
    date_hierarchy = "date"
    search_fields = ("supplier__name", "supplier__serial_number", "note")


@admin.register(SupplierSuitEntry)
class SupplierSuitEntryAdmin(admin.ModelAdmin):
    list_display = (
        "date",
        "supplier",
        "item_type",
        "qty",
        "rate",
        "amount",
        "order_item",
    )
    list_filter = ("item_type",)
    date_hierarchy = "date"
    search_fields = ("supplier__name", "supplier__serial_number")
