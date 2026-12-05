from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import (
    CatalogItem,
    Customer,
    Order,
    OrderItem,
    Supplier,
    SupplierPayment,
    SupplierRate,
    SupplierSuitEntry,
)


def week_start_for(day):
    return day - timedelta(days=day.weekday())


class SupplierApiTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tailor", password="tailor123"
        )
        self.client.force_authenticate(self.user)
        self.today = timezone.localdate()
        self.week_start = week_start_for(self.today)
        CatalogItem.objects.get_or_create(
            code="simple_suit", defaults={"name": "Simple Suit"}
        )
        CatalogItem.objects.get_or_create(
            code="designing_suit", defaults={"name": "Designing Suit"}
        )

    def test_create_supplier_with_type_rates(self):
        response = self.client.post(
            "/api/suppliers/",
            {
                "name": "Rashid Karigar",
                "phone": "03001234567",
                "supplier_type": "karigar",
                "default_rate_per_suit": "500.00",
                "rates": [{"item_type": "designing_suit", "rate": "800.00"}],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["serial_number"], "SUP-1001")
        supplier = Supplier.objects.get(pk=response.data["id"])
        self.assertEqual(supplier.rate_for("simple_suit"), Decimal("500.00"))
        self.assertEqual(supplier.rate_for("designing_suit"), Decimal("800.00"))

    def test_supplier_rate_rejects_unknown_item_type(self):
        response = self.client.post(
            "/api/suppliers/",
            {
                "name": "Bad Rate",
                "default_rate_per_suit": "100.00",
                "rates": [{"item_type": "not_a_catalog_item", "rate": "200.00"}],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400, response.data)

    def test_payment_amount_must_be_positive(self):
        supplier = Supplier.objects.create(
            name="Rashid Karigar", default_rate_per_suit=Decimal("500.00")
        )

        response = self.client.post(
            "/api/supplier-payments/",
            {"supplier": supplier.id, "amount": "0.00"},
            format="json",
        )

        self.assertEqual(response.status_code, 400, response.data)

    def test_payment_sets_created_by(self):
        supplier = Supplier.objects.create(name="Rashid Karigar")

        response = self.client.post(
            "/api/supplier-payments/",
            {"supplier": supplier.id, "amount": "5000.00"},
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(SupplierPayment.objects.get().created_by, self.user)

    def test_suit_entry_uses_supplier_rate(self):
        supplier = Supplier.objects.create(
            name="Rashid Karigar", default_rate_per_suit=Decimal("500.00")
        )
        SupplierRate.objects.create(
            supplier=supplier, item_type="designing_suit", rate=Decimal("800.00")
        )

        response = self.client.post(
            "/api/supplier-suit-entries/",
            {"supplier": supplier.id, "item_type": "designing_suit", "qty": "2"},
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["rate"], "800.00")
        self.assertEqual(response.data["amount"], "1600.00")

    def test_weekly_summary_advance_model(self):
        supplier = Supplier.objects.create(
            name="Rashid Karigar", default_rate_per_suit=Decimal("500.00")
        )
        SupplierPayment.objects.create(
            supplier=supplier, date=self.today, amount=Decimal("10000.00")
        )
        SupplierSuitEntry.objects.create(
            supplier=supplier,
            date=self.today,
            item_type="simple_suit",
            qty=Decimal("10"),
            rate=supplier.rate_for("simple_suit"),
        )
        SupplierSuitEntry.objects.create(
            supplier=supplier,
            date=self.today,
            item_type="designing_suit",
            qty=Decimal("2"),
            rate=Decimal("800.00"),
        )

        response = self.client.get(
            "/api/suppliers/weekly-summary/",
            {"week_start": self.week_start.isoformat()},
        )

        self.assertEqual(response.status_code, 200, response.data)
        row = response.data["suppliers"][0]
        self.assertEqual(row["suits_qty"], 12.0)
        self.assertEqual(row["suits_value"], "6600.00")
        self.assertEqual(row["paid"], "10000.00")
        self.assertEqual(row["balance"], "3400.00")
        self.assertEqual(row["payable"], "0.00")
        self.assertEqual(row["all_time_balance"], "3400.00")
        self.assertEqual(response.data["totals"]["balance"], "3400.00")

    def test_weekly_summary_reports_payable_when_suits_exceed_payments(self):
        supplier = Supplier.objects.create(
            name="Rashid Karigar", default_rate_per_suit=Decimal("500.00")
        )
        SupplierPayment.objects.create(
            supplier=supplier, date=self.today, amount=Decimal("1000.00")
        )
        SupplierSuitEntry.objects.create(
            supplier=supplier,
            date=self.today,
            qty=Decimal("4"),
            rate=Decimal("500.00"),
        )

        response = self.client.get(
            "/api/suppliers/weekly-summary/",
            {"week_start": self.week_start.isoformat()},
        )

        row = response.data["suppliers"][0]
        self.assertEqual(row["balance"], "-1000.00")
        self.assertEqual(row["payable"], "1000.00")

    def test_daily_summary_groups_by_supplier(self):
        supplier = Supplier.objects.create(name="Rashid Karigar")
        SupplierPayment.objects.create(
            supplier=supplier, date=self.today, amount=Decimal("3000.00")
        )
        SupplierPayment.objects.create(
            supplier=supplier, date=self.today, amount=Decimal("2000.00")
        )
        SupplierSuitEntry.objects.create(
            supplier=supplier,
            date=self.today,
            qty=Decimal("6"),
            rate=Decimal("500.00"),
        )

        response = self.client.get(
            "/api/suppliers/daily-summary/", {"date": self.today.isoformat()}
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["total_paid"], "5000.00")
        self.assertEqual(response.data["total_suits_qty"], 6.0)
        row = response.data["suppliers"][0]
        self.assertEqual(row["payments_count"], 2)
        self.assertEqual(row["payments_total"], "5000.00")

    def test_collect_from_orders_is_idempotent(self):
        supplier = Supplier.objects.create(
            name="Rashid Karigar", default_rate_per_suit=Decimal("500.00")
        )
        customer = Customer.objects.create(
            name="Ali", phone="03001234567", serial_number="CUST-1001"
        )
        order = Order.objects.create(
            customer=customer,
            booking_date=self.today,
            delivery_date=self.today,
        )
        OrderItem.objects.create(
            order=order,
            item_type="simple_suit",
            qty=Decimal("3"),
            rate=Decimal("1000.00"),
            supplier=supplier,
        )

        first = self.client.post(
            f"/api/suppliers/{supplier.id}/collect-from-orders/", {}, format="json"
        )
        second = self.client.post(
            f"/api/suppliers/{supplier.id}/collect-from-orders/", {}, format="json"
        )

        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data, {"created": 1, "skipped": 0})
        self.assertEqual(second.data, {"created": 0, "skipped": 1})
        entry = SupplierSuitEntry.objects.get()
        self.assertEqual(entry.qty, Decimal("3.00"))
        self.assertEqual(entry.rate, Decimal("500.00"))
        self.assertEqual(entry.date, order.booking_date)

    def test_invalid_date_filter_returns_400(self):
        response = self.client.get("/api/supplier-payments/", {"date": "05-12-2026"})

        self.assertEqual(response.status_code, 400, response.data)

    def test_supplier_search_and_type_filter(self):
        Supplier.objects.create(name="Rashid Karigar", supplier_type="karigar")
        Supplier.objects.create(name="Fabric Wala", supplier_type="fabric")

        response = self.client.get("/api/suppliers/", {"type": "fabric"})

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Fabric Wala")
