"""Password-reset OTP helpers — generation, hashing, verification, email.

Design goals (low RAM / low storage / secure):

- 6-digit numeric code from `secrets` (cryptographically random).
- Only a salted PBKDF2-SHA256 hash of the code is stored — never the code.
- 5-minute lifetime, 60-second resend cooldown, 5 wrong entries per code.
- One HTML email in the visitor's language (en / বাংলা), no images.
"""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.utils import timezone

from accounts.models import PasswordResetOTP
from core.i18n_local import get_lang

CODE_LENGTH = 6
OTP_TTL_SECONDS = 5 * 60          # code expires after 5 minutes
RESEND_COOLDOWN_SECONDS = 60      # wait between two codes for one email
MAX_ATTEMPTS = 5                  # wrong entries allowed per code
HOURLY_SEND_LIMIT = 5             # codes per email per hour (anti email-bomb)
_PBKDF2_ITERATIONS = 50_000       # ~20 ms on low-RAM hosting; strong for 10^6 codes


def generate_code():
    """Uniformly random 6-digit string, including leading zeros (000000-999999)."""
    return f"{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}"


def _hash_code(code, salt):
    """PBKDF2-HMAC-SHA256 — 50k iterations, per-record random salt."""
    return hashlib.pbkdf2_hmac(
        "sha256", code.encode(), salt.encode(), _PBKDF2_ITERATIONS
    ).hex()


def create_otp(email):
    """Create a fresh OTP row for `email`, superseding all previous ones.

    Superseded rows are marked used immediately and used rows older than a
    day are deleted, keeping the table tiny (storage-optimized).

    Returns (record, code) — `code` exists only in memory until the email
    leaves the server.
    """
    email = email.strip().lower()
    PasswordResetOTP.objects.filter(email=email, is_used=False).update(is_used=True)
    PasswordResetOTP.objects.filter(
        email=email, is_used=True, created_at__lt=timezone.now() - timedelta(days=1)
    ).delete()

    code = generate_code()
    salt = secrets.token_hex(8)
    record = PasswordResetOTP(
        email=email,
        code_hash=_hash_code(code, salt),
        salt=salt,
        expires_at=timezone.now() + timedelta(seconds=OTP_TTL_SECONDS),
    )
    record.save()
    return record, code


def verify_code(record, code):
    """Constant-response hash check. The caller handles attempt counting."""
    return secrets.compare_digest(record.code_hash, _hash_code(code.strip(), record.salt))


def send_otp_email(email, code):
    """Render + send the bilingual OTP email. Raises on SMTP failure.

    Language comes from the thread-local set by the context processor, so
    call `set_lang(session_lang)` in the view before sending.
    """
    html = render_to_string("emails/otp_email.html", {"code": code})
    subject = ("Your password reset code — Crochet with Ema" if get_lang() == "en"
               else "পাসওয়ার্ড রিসেট কোড — Crochet with Ema")
    msg = EmailMessage(subject, html, settings.DEFAULT_FROM_EMAIL, [email])
    msg.content_subtype = "html"
    msg.send()


def masked_email(email):
    """a***@gmail.com — enough to recognize, not enough to leak."""
    try:
        local, domain = email.rsplit("@", 1)
    except ValueError:
        return email
    shown = local[0] if local else "*"
    return f"{shown}{'*' * max(len(local) - 1, 3)}@{domain}"
