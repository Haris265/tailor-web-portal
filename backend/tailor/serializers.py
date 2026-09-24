from decimal import Decimal
import re

from django.db import transaction
from rest_framework import serializers

from .models import (
    CatalogItem,
    Customer,
    Measurement,
    MeasurementFieldsMixin,
    Order,
    OrderItem,
    OrderMeasurement,
)

MEASUREMENT_FIELDS = MeasurementFieldsMixin.measurement_field_names()


class CatalogItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatalogItem
        fields = [
            "id",
            "name",
            "code",
            "default_rate",
            "sort_order",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "code", "created_at"]

    def create(self, validated_data):
        # code auto-generated on model.save when blank
        return CatalogItem.objects.create(**validated_data)


class MeasurementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Measurement
        fields = ["id", "customer", *MEASUREMENT_FIELDS]
        read_only_fields = ["id"]


class MeasurementNestedSerializer(serializers.ModelSerializer):
    class Meta:
        model = Measurement
        fields = ["id", *MEASUREMENT_FIELDS]
        read_only_fields = ["id"]


class CustomerSerializer(serializers.ModelSerializer):
    measurement = MeasurementNestedSerializer(required=False, allow_null=True)

    class Meta:
        model = Customer
        fields = [
            "id",
            "serial_number",
            "name",
            "phone",
            "address",
            "created_at",
            "measurement",
        ]
        read_only_fields = ["id", "serial_number", "created_at"]

    def validate_phone(self, value):
        digits = "".join(ch for ch in (value or "") if ch.isdigit())
        if digits.startswith("92") and len(digits) >= 12:
            digits = digits[2:]
        if digits.startswith("0"):
            local = digits
        else:
            local = f"0{digits}" if digits else ""
        if not re.fullmatch(r"03\d{9}", local):
            raise serializers.ValidationError(
                "Enter a valid Pakistani mobile number (03XXXXXXXXX)."
            )
        return local

    def create(self, validated_data):
        measurement_data = validated_data.pop("measurement", None)
        customer = Customer.objects.create(**validated_data)
        if measurement_data is not None:
            Measurement.objects.create(customer=customer, **measurement_data)
        return customer

    def update(self, instance, validated_data):
        measurement_data = validated_data.pop("measurement", None)
        instance.name = validated_data.get("name", instance.name)
        instance.phone = validated_data.get("phone", instance.phone)
        instance.address = validated_data.get("address", instance.address)
        instance.save()

        if measurement_data is not None:
            measurement, _ = Measurement.objects.get_or_create(customer=instance)
            for attr, value in measurement_data.items():
                setattr(measurement, attr, value)
            measurement.save()

        return instance


class CustomerBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "serial_number", "name", "phone", "address"]


class OrderMeasurementSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderMeasurement
        fields = ["id", *MEASUREMENT_FIELDS]
        read_only_fields = ["id"]


class OrderItemSerializer(serializers.ModelSerializer):
    amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True
    )

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "item_type",
            "item_name",
            "qty",
            "rate",
            "amount",
            "sort_order",
        ]
        read_only_fields = ["id", "amount"]


class OrderSerializer(serializers.ModelSerializer):
    customer_detail = CustomerBriefSerializer(source="customer", read_only=True)
    measurement = OrderMeasurementSerializer(required=False, allow_null=True)
    items = OrderItemSerializer(many=True, required=False)
    balance_due = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True
    )
    order_number = serializers.CharField(read_only=True)
    sr_no = serializers.IntegerField(read_only=True)
    total_amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, read_only=True
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "sr_no",
            "customer",
            "customer_detail",
            "booking_date",
            "delivery_date",
            "total_amount",
            "advance_paid",
            "balance_due",
            "status",
            "measurement",
            "items",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "order_number",
            "sr_no",
            "total_amount",
            "balance_due",
            "created_at",
        ]

    def _sync_customer_measurement(self, customer, measurement_data):
        if not measurement_data:
            return
        profile, _ = Measurement.objects.get_or_create(customer=customer)
        for attr, value in measurement_data.items():
            setattr(profile, attr, value)
        profile.save()

    def _upsert_order_measurement(self, order, measurement_data):
        if measurement_data is None:
            return
        measurement, _ = OrderMeasurement.objects.get_or_create(order=order)
        for attr, value in measurement_data.items():
            setattr(measurement, attr, value)
        measurement.save()
        self._sync_customer_measurement(order.customer, measurement_data)

    def _replace_items(self, order, items_data):
        if items_data is None:
            return
        order.items.all().delete()
        for index, item in enumerate(items_data):
            qty = item.get("qty") or Decimal("0")
            rate = item.get("rate") or Decimal("0")
            item_type = item["item_type"]
            item_name = item.get("item_name") or ""
            if not item_name:
                catalog = CatalogItem.objects.filter(code=item_type).first()
                item_name = catalog.name if catalog else item_type
            OrderItem.objects.create(
                order=order,
                item_type=item_type,
                item_name=item_name,
                qty=qty,
                rate=rate,
                sort_order=item.get("sort_order", index),
            )

    @transaction.atomic
    def create(self, validated_data):
        measurement_data = validated_data.pop("measurement", None)
        items_data = validated_data.pop("items", None)
        validated_data["total_amount"] = Decimal("0.00")
        order = Order.objects.create(**validated_data)
        self._upsert_order_measurement(order, measurement_data)
        self._replace_items(order, items_data)
        order.recalculate_totals(save=True)
        return order

    @transaction.atomic
    def update(self, instance, validated_data):
        measurement_data = validated_data.pop("measurement", None)
        items_data = validated_data.pop("items", None)

        for attr in ("customer", "booking_date", "delivery_date", "advance_paid", "status"):
            if attr in validated_data:
                setattr(instance, attr, validated_data[attr])
        instance.save()

        if measurement_data is not None:
            self._upsert_order_measurement(instance, measurement_data)
        if items_data is not None:
            self._replace_items(instance, items_data)

        instance.recalculate_totals(save=True)
        return instance
