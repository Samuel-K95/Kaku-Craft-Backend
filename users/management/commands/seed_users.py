"""
Management command: seed_users
-------------------------------
Creates one seeded account per role if it doesn't already exist.
Also ensures the super_admin account has can_impersonate=True.

Usage:
    python manage.py seed_users
    python manage.py seed_users --reset   # deletes & re-creates all seed accounts
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()

SEED_ACCOUNTS = [
    {
        "email": "customer@kekucraft.com",
        "full_name": "Demo Customer",
        "password": "KekuCustomer2024!",
        "role": "customer",
        "is_staff": False,
        "is_superuser": False,
        "can_impersonate": False,
    },
    {
        "email": "expert@kekucraft.com",
        "full_name": "Demo Expert",
        "password": "KekuExpert2024!",
        "role": "expert",
        "is_staff": False,
        "is_superuser": False,
        "can_impersonate": False,
    },
    {
        "email": "admin@kekucraft.com",
        "full_name": "Demo Admin",
        "password": "KekuAdmin2024!",
        "role": "admin",
        "is_staff": True,
        "is_superuser": False,
        "can_impersonate": False,
    },
    {
        "email": "superadmin@kekucraft.com",
        "full_name": "Super Admin",
        "password": "KekuSuperAdmin2024!",
        "role": "super_admin",
        "is_staff": True,
        "is_superuser": True,
        "can_impersonate": True,  # <-- can sign in as any non-admin user
    },
]


class Command(BaseCommand):
    help = "Seed one account per role (customer, expert, admin, super_admin)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing seed accounts and re-create them.",
        )

    def handle(self, *args, **options):
        reset = options["reset"]

        for account in SEED_ACCOUNTS:
            email = account["email"]

            if reset:
                deleted, _ = User.objects.filter(email=email).delete()
                if deleted:
                    self.stdout.write(self.style.WARNING(f"  Deleted existing: {email}"))

            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "full_name": account["full_name"],
                    "role": account["role"],
                    "is_staff": account["is_staff"],
                    "is_superuser": account["is_superuser"],
                    "can_impersonate": account["can_impersonate"],
                    "is_active": True,
                    "email_verified": True,
                },
            )

            if created:
                user.set_password(account["password"])
                user.save(update_fields=["password"])
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  Created [{account['role']:12s}] {email}  (pw: {account['password']})"
                    )
                )
            else:
                # Keep seed accounts sign-in ready (verified + impersonate flag).
                updates = []
                if user.can_impersonate != account["can_impersonate"]:
                    user.can_impersonate = account["can_impersonate"]
                    updates.append("can_impersonate")
                if not user.email_verified:
                    user.email_verified = True
                    updates.append("email_verified")
                if updates:
                    user.save(update_fields=updates)
                self.stdout.write(f"  Already exists: {email} (skipped)")

        self.stdout.write(self.style.SUCCESS("\nDone. All seed accounts are ready."))
