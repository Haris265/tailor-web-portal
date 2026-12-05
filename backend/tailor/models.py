from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Max
from django.utils import timezone


class Customer(models.Model):
    serial_number = models.CharField(max_length=20, unique=True, blank=True)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    address = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.serial_number} — {self.name}"

    def save(self, *args, **kwargs):
        if not self.serial_number:
            self.serial_number = self._generate_serial_number()
        super().save(*args, **kwargs)

    @classmethod
    def _generate_serial_number(cls):
        last = (
            cls.objects.filter(serial_number__startswith="CUST-")
            .aggregate(Max("serial_number"))
            .get("serial_number__max")
        )
        if last:
            try:
                next_num = int(last.split("-")[1]) + 1
            except (IndexError, ValueError):
                next_num = 1001
        else:
            next_num = 1001
        return f"CUST-{next_num}"


class MeasurementFieldsMixin(models.Model):
    """Shared body / style fields for customer profile and per-order sheets."""

    # Shirt & Shalwar Kameez
    length = models.FloatField(default=0)
    chest = models.FloatField(default=0)
    waist = models.FloatField(default=0)
    hip = models.FloatField(default=0)
    shoulder = models.FloatField(default=0)
    sleeve = models.FloatField(default=0)
    collar = models.FloatField(default=0)
    shalwar_length = models.FloatField(default=0)
    bottom_shalwar = models.FloatField(default=0)
    pajama_length = models.FloatField(default=0)
    pajama_bottom = models.FloatField(default=0)
    other = models.CharField(max_length=255, blank=True, default="")

    # Ready size
    ready_chest = models.FloatField(default=0)
    ready_waist = models.FloatField(default=0)
    ready_hip = models.FloatField(default=0)
    ready_daman = models.FloatField(default=0)
    ready_arms = models.FloatField(default=0)

    # Coat & Pant
    pant_length = models.FloatField(default=0)
    coat_pant_waist = models.FloatField(default=0)
    coat_pant_hip = models.FloatField(default=0)
    inseam_length = models.FloatField(default=0)
    thigh = models.FloatField(default=0)
    knee = models.FloatField(default=0)
    pant_bottom = models.FloatField(default=0)
    coat_length = models.FloatField(default=0)
    fly = models.FloatField(default=0)
    wc_length = models.FloatField(default=0)
    wc_shoulder = models.FloatField(default=0)
    half_full_back = models.CharField(max_length=20, blank=True, default="")

    # Style options
    style_sherwani = models.BooleanField(default=False)
    style_collar = models.BooleanField(default=False)
    style_cuff_sleeve = models.BooleanField(default=False)
    style_gol_sleeve = models.BooleanField(default=False)
    style_front_pocket = models.BooleanField(default=False)
    style_side_pocket = models.BooleanField(default=False)
    style_shalwar_pocket = models.BooleanField(default=False)
    style_daman_chowkor = models.BooleanField(default=False)
    style_daman_gol = models.BooleanField(default=False)

    notes = models.TextField(blank=True, default="")

    class Meta:
        abstract = True

    @classmethod
    def measurement_field_names(cls):
        return [
            "length",
            "chest",
            "waist",
            "hip",
            "shoulder",
            "sleeve",
            "collar",
            "shalwar_length",
            "bottom_shalwar",
            "pajama_length",
            "pajama_bottom",
            "other",
            "ready_chest",
            "ready_waist",
            "ready_hip",
            "ready_daman",
            "ready_arms",
            "pant_length",
            "coat_pant_waist",
            "coat_pant_hip",
            "inseam_length",
            "thigh",
            "knee",
            "pant_bottom",
            "coat_length",
            "fly",
            "wc_length",
            "wc_shoulder",
            "half_full_back",
            "style_sherwani",
            "style_collar",
            "style_cuff_sleeve",
            "style_gol_sleeve",
            "style_front_pocket",
            "style_side_pocket",
            "style_shalwar_pocket",
            "style_daman_chowkor",
            "style_daman_gol",
            "notes",
        ]

    def as_measurement_dict(self):
        return {name: getattr(self, name) for name in self.measurement_field_names()}


class Measurement(MeasurementFieldsMixin):
    customer = models.OneToOneField(
        Customer,
        on_delete=models.CASCADE,
        related_name="measurement",
    )

    def __str__(self):
        return f"Measurements for {self.customer.serial_number}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        READY = "ready", "Ready"
        DELIVERED = "delivered", "Delivered"

    order_number = models.CharField(max_length=20, unique=True, blank=True)
    sr_no = models.PositiveIntegerField(unique=True, blank=True, null=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="orders",
    )
    booking_date = models.DateField()
    delivery_date = models.DateField()
    total_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    advance_paid = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    balance_due = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"#{self.sr_no or self.order_number} — {self.customer.name}"

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = self._generate_order_number()
        if self.sr_no is None:
            self.sr_no = self._generate_sr_no()
        balance = self.total_amount - self.advance_paid
        self.balance_due = balance if balance > 0 else Decimal("0.00")
        super().save(*args, **kwargs)

    def recalculate_totals(self, save=True):
        total = Decimal("0.00")
        for item in self.items.all():
            total += item.amount or Decimal("0.00")
        self.total_amount = total
        balance = self.total_amount - self.advance_paid
        self.balance_due = balance if balance > 0 else Decimal("0.00")
        if save:
            self.save(update_fields=["total_amount", "balance_due"])

    @classmethod
    def _generate_order_number(cls):
        last = (
            cls.objects.filter(order_number__startswith="ORD-")
            .aggregate(Max("order_number"))
            .get("order_number__max")
        )
        if last:
            try:
                next_num = int(last.split("-")[1]) + 1
            except (IndexError, ValueError):
                next_num = 1001
        else:
            next_num = 1001
        return f"ORD-{next_num}"

    @classmethod
    def _generate_sr_no(cls):
        last = cls.objects.aggregate(Max("sr_no")).get("sr_no__max")
        if last:
            return last + 1
        return 1001


class OrderMeasurement(MeasurementFieldsMixin):
    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name="measurement",
    )

    def __str__(self):
        return f"Measurements for order #{self.order.sr_no}"


class CatalogItem(models.Model):
    name = models.CharField(max_length=150)
    code = models.SlugField(max_length=64, unique=True, blank=True)
    default_rate = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.code and self.name:
            base = (
                self.name.strip()
                .lower()
                .replace(" ", "_")
                .replace("-", "_")
            )
            base = "".join(ch for ch in base if ch.isalnum() or ch == "_") or "item"
            code = base
            n = 2
            while CatalogItem.objects.filter(code=code).exclude(pk=self.pk).exists():
                code = f"{base}_{n}"
                n += 1
            self.code = code
        super().save(*args, **kwargs)


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )
    item_type = models.CharField(max_length=64)
    item_name = models.CharField(max_length=150, blank=True, default="")
    qty = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    supplier = models.ForeignKey(
        "Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
    )

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        label = self.item_name or self.item_type
        return f"{label} — {self.order}"

    def save(self, *args, **kwargs):
        self.amount = (self.qty or Decimal("0")) * (self.rate or Decimal("0"))
        super().save(*args, **kwargs)


class Supplier(models.Model):
    class SupplierType(models.TextChoices):
        KARIGAR = "karigar", "Karigar (Stitching)"
        FABRIC = "fabric", "Fabric Supplier"
        OTHER = "other", "Other"

    serial_number = models.CharField(max_length=20, unique=True, blank=True)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30, blank=True, default="")
    address = models.CharField(max_length=255, blank=True, default="")
    supplier_type = models.CharField(
        max_length=20,
        choices=SupplierType.choices,
        default=SupplierType.KARIGAR,
    )
    default_rate_per_suit = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.serial_number} — {self.name}"

    def save(self, *args, **kwargs):
        if not self.serial_number:
            self.serial_number = self._generate_serial_number()
        super().save(*args, **kwargs)

    @classmethod
    def _generate_serial_number(cls):
        last = (
            cls.objects.filter(serial_number__startswith="SUP-")
            .aggregate(Max("serial_number"))
            .get("serial_number__max")
        )
        if last:
            try:
                next_num = int(last.split("-")[1]) + 1
            except (IndexError, ValueError):
                next_num = 1001
        else:
            next_num = 1001
        return f"SUP-{next_num}"

    def rate_for(self, item_type):
        override = self.rates.filter(item_type=item_type).first()
        return override.rate if override else self.default_rate_per_suit


class SupplierRate(models.Model):
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="rates",
    )
    item_type = models.CharField(max_length=64)
    rate = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )

    class Meta:
        ordering = ["item_type"]
        unique_together = [("supplier", "item_type")]

    def __str__(self):
        return f"{self.supplier.name} — {self.item_type} @ {self.rate}"


class SupplierPayment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        BANK = "bank", "Bank Transfer"
        OTHER = "other", "Other"

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="payments",
    )
    date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(
        max_length=20,
        choices=Method.choices,
        default=Method.CASH,
    )
    note = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.supplier.name} — {self.amount} on {self.date}"


class SupplierSuitEntry(models.Model):
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="suit_entries",
    )
    date = models.DateField(default=timezone.localdate)
    item_type = models.CharField(max_length=64, default="simple_suit")
    qty = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    order_item = models.OneToOneField(
        OrderItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_suit_entry",
    )
    note = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.supplier.name} — {self.qty} x {self.item_type}"

    def save(self, *args, **kwargs):
        self.amount = (self.qty or Decimal("0")) * (self.rate or Decimal("0"))
        super().save(*args, **kwargs)
