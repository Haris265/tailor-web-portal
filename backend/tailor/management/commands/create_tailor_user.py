from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the default tailor shopkeeper user (tailor / tailor123)."

    def handle(self, *args, **options):
        User = get_user_model()
        username = "tailor"
        password = "tailor123"

        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "is_staff": True,
                "is_active": True,
            },
        )

        if created:
            user.set_password(password)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Created user '{username}'."))
        else:
            user.set_password(password)
            user.is_active = True
            user.save()
            self.stdout.write(
                self.style.WARNING(f"User '{username}' already existed; password reset.")
            )
