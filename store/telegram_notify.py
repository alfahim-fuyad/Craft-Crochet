"""Telegram notification for NEW orders — optional, env-driven, fail-safe.

Enable by setting TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the Render
environment (Dashboard → Environment). When either variable is missing the
helper is a silent no-op, so local development and existing deployments are
unaffected. Uses only the Python stdlib (urllib) — no new dependencies.

Privacy: messages contain order id, items, quantity, total, payment method
and status ONLY — never customer phone numbers, addresses or emails.

Safety: every failure is caught and logged; checkout must always succeed
even when Telegram is unreachable. A per-order cache flag prevents
duplicate notifications for the same order.
"""
import json
import logging
import os
import urllib.request

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

_TIMEOUT = 10  # seconds
_DUP_KEY = "tg_order_notified:{pk}"
_DUP_TTL = 60 * 60 * 24  # duplicate-guard window: 24 hours


def _send_message(token, chat_id, text):
    """POST one message to the Bot API. Raises on network/API errors."""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }).encode()
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
        body = json.loads(resp.read().decode())
        return bool(body.get("ok"))


def _build_text(order):
    currency = getattr(settings, "CURRENCY", "৳")
    lines = [
        "🛒 New order received",
        f"Order: {order.order_number}",
        "Items:",
    ]
    for item in order.items.all():
        lines.append(f"• {item.product_name} × {item.quantity} — {currency}{item.line_total}")
    lines.append(f"Total: {currency}{order.total}")
    lines.append(f"Payment: {order.get_payment_method_display()}")
    lines.append(f"Status: {order.get_status_display()}")
    return "\n".join(lines)


def notify_new_order(order_pk):
    """Send one Telegram alert for a newly created order. Never raises.

    Returns True when a notification was delivered, False when the feature
    is disabled, the order is missing, an alert was already sent for this
    order, or Telegram could not be reached.
    """
    try:
        token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
        chat_id = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
        if not token or not chat_id:
            return False  # not configured — feature stays off

        # cache.add() succeeds only when the key is absent → duplicate guard
        dup_key = _DUP_KEY.format(pk=order_pk)
        if not cache.add(dup_key, 1, _DUP_TTL):
            logger.info("Telegram alert for order %s already sent", order_pk)
            return False

        from store.models import Order  # local import: avoid app-load cycles

        order = Order.objects.filter(pk=order_pk).first()
        if order is None:
            return False

        return _send_message(token, chat_id, _build_text(order))
    except Exception:
        # Telegram is a convenience — never let it break order placement.
        logger.warning("Telegram order alert failed for order %s", order_pk, exc_info=True)
        return False
