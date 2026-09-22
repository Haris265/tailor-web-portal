from decimal import Decimal

from django.db import migrations


DEFAULT_CATALOG = [
    ("simple_suit", "Simple Suit", 0),
    ("designing_suit", "Designing Suit", 1),
    ("embroidery_suit", "Embroidery Suit", 2),
    ("shilling_suit", "Shilling Suit", 3),
    ("fabric_amount", "Fabric Amount", 4),
    ("west_coat", "West Coat", 5),
    ("prince_coat", "Prince Coat", 6),
]

LEGACY_NAMES = {code: name for code, name, _ in DEFAULT_CATALOG}


def seed_catalog_and_backfill(apps, schema_editor):
    CatalogItem = apps.get_model("tailor", "CatalogItem")
    OrderItem = apps.get_model("tailor", "OrderItem")

    for code, name, sort_order in DEFAULT_CATALOG:
        CatalogItem.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "default_rate": Decimal("0.00"),
                "sort_order": sort_order,
                "is_active": True,
            },
        )

    for item in OrderItem.objects.all():
        if not item.item_name:
            item.item_name = LEGACY_NAMES.get(item.item_type, item.item_type)
            item.save(update_fields=["item_name"])


def unseed_catalog(apps, schema_editor):
    CatalogItem = apps.get_model("tailor", "CatalogItem")
    codes = [code for code, _, _ in DEFAULT_CATALOG]
    CatalogItem.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("tailor", "0003_catalog_item_and_orderitem_name"),
    ]

    operations = [
        migrations.RunPython(seed_catalog_and_backfill, unseed_catalog),
    ]
