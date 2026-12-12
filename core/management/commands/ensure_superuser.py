"""
Create (or repair) the Django admin superuser from environment variables.

Reads from .env / environment:
    DJANGO_SUPERUSER_USERNAME
    DJANGO_SUPERUSER_EMAIL
    DJANGO_SUPERUSER_PASSWORD

Usage:
    python manage.py ensure_superuser

Behaviour:
- Missing variables  -> prints a notice and does nothing (safe on any deploy).
- User does not exist -> creates the superuser (+ profile).
- User exists        -> promotes to superuser/staff, syncs the e-mail, and
                        only resets the password when --reset-password is given.
"""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    help = "Ensure the admin superuser exists, created from DJANGO_SUPERUSER_* env vars."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-password",
            action="store_true",
            help="Also reset the password (from env) if the user already exists.",
        )

    def handle(self, *args, **options):
        username = (os.environ.get("DJANGO_SUPERUSER_USERNAME") or "").strip()
        email = (os.environ.get("DJANGO_SUPERUSER_EMAIL") or "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD") or ""

        if not username or not password:
            self.stdout.write(self.style.WARNING(
                "DJANGO_SUPERUSER_USERNAME / DJANGO_SUPERUSER_PASSWORD not set — skipped. "
                "Add them to .env (see example.env)."
            ))
            return

        user = User.objects.filter(username=username).first()
        if user is None:
            user = User.objects.create_superuser(
                username=username, email=email, password=password,
                first_name=username.capitalize(),
            )
            self._ensure_profile(user)
            self.stdout.write(self.style.SUCCESS(
                f"Superuser created: {username} ({email})"
            ))
            return

        changed = []
        if not (user.is_superuser and user.is_staff):
            user.is_superuser = True
            user.is_staff = True
            changed.append("promoted to superuser")
        if email and user.email != email:
            user.email = email
            changed.append("email synced")
        if options.get("reset_password"):
            user.set_password(password)
            changed.append("password reset from env")
        if changed:
            user.save()
            self._ensure_profile(user)
            self.stdout.write(self.style.SUCCESS(
                f"Superuser updated: {username} — " + ", ".join(changed)
            ))
        else:
            self.stdout.write(f"Superuser already exists: {username}")

    def _ensure_profile(self, user):
        from accounts.models import Profile

        profile, created = Profile.objects.get_or_create(user=user)
        if created:
            self.stdout.write(f"Profile created for {user.username}")
