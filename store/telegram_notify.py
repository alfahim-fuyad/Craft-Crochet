"""Telegram notification for NEW orders — optional, env-driven, fail-safe.

Enable by setting TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the Render
environment (Dashboard → Environment). When either variable is missing the
helper is a silent no-op, so local development and existing deployments are
unaffected. Uses only the Python stdlib (urllib) — no new dependencies.

Message content: order id, customer name / phone / delivery address (with
fallbacks to the buyer's Profile and default Address when the order snapshot
is incomplete), itemised products with quantities and unit prices, subtotal,
discount, delivery charge, total, payment method, payment status and order
status — everything the store owner needs to fulfil the order at a glance.

Privacy: the bot token is never logged and never appears in any message.

Safety: every failure is caught and logged; checkout must always succeed
even when Telegram is unreachable. A per-order cache flag prevents
duplicate notifications for the same order, and the alert fires only after
the order transaction has committed (see store.views.place_order).
"""
import json
import logging
import os
import re
import urllib.error
import urllib.request
from html import escape, unescape

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)

_TIMEOUT = 10  # seconds
_DUP_KEY = "tg_order_notified:{pk}"
_DUP_TTL = 60 * 60 * 24  # duplicate-guard window: 24 hours
_MISSING = "N/A"  # shown when a piece of customer data is unavailable


def _send_message(token, chat_id, text, parse_mode=None):
    """POST one message to the Bot API.

    Returns True when Telegram accepted the message, False when the API
    rejected it (the caller may then retry without parse_mode). Network
    errors raise. The bot token is never included in any log or message.
    """
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }
    if parse_mode:
        payload["parse_mode"] = parse_mode
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            body = json.loads(resp.read().decode())
            return bool(body.get("ok"))
    except urllib.error.HTTPError as exc:
        # API rejected the request (e.g. bad markup) — surface it as a plain
        # False so the caller can retry without parse mode. Never logged with
        # the URL, which contains the token.
        try:
            body = json.loads(exc.read().decode())
            return bool(body.get("ok"))
        except Exception:
            return False


def _clean(value):
    """Trim a value and return a readable placeholder when it is missing."""
    text = str(value or "").strip()
    return text if text else _MISSING


def _money(amount):
    """Format a Decimal like the site: '৳350' when whole, '৳350.50' otherwise."""
    try:
        value = float(amount)
    except (TypeError, ValueError):
        value = 0.0
    return f"{value:.2f}" if value % 1 else f"{value:.0f}"


def _humanize(value):
    """'unpaid' → 'Unpaid', 'awaiting_payment' → 'Awaiting Payment'."""
    text = str(value or "").strip().replace("_", " ")
    return text.title() if text else _MISSING


def _order_time(order):
    """Local (Asia/Dhaka) creation time, e.g. '18 Dec 2026, 02:35 PM'."""
    created = getattr(order, "created_at", None)
    if not created:
        return _MISSING
    try:
        created = timezone.localtime(created)
    except Exception:
        pass
    return created.strftime("%d %b %Y, %I:%M %p")


def _customer_info(order):
    """Collect customer name / phone / delivery address for one order.

    Primary source is the billing/shipping snapshot stored on the Order
    itself (full_name, phone, address, city, district, postal_code). Any
    piece that is missing there falls back to the ordering user's Profile
    and default Address, and finally to a readable placeholder — so guest
    orders, half-filled profiles and deleted users all render gracefully.
    """
    user = getattr(order, "user", None)
    # getattr() is safe: a missing Profile raises a subclass of AttributeError.
    profile = getattr(user, "profile", None) if user is not None else None
    # Meta ordering puts the default (is_default=True) address first.
    address = user.addresses.first() if user is not None else None

    # Name: order snapshot → user full name → profile full name
    name = (order.full_name or "").strip()
    if not name and user is not None:
        name = (user.get_full_name() or "").strip()
    if not name and profile is not None:
        name = (getattr(profile, "full_name", "") or "").strip()

    # Phone: order snapshot → profile phone → default address phone
    phone = (order.phone or "").strip()
    if not phone and profile is not None:
        phone = (getattr(profile, "phone", "") or "").strip()
    if not phone and address is not None:
        phone = (getattr(address, "phone", "") or "").strip()

    # Delivery address: order snapshot → default saved address
    parts = [
        (order.address or "").strip(),
        (order.city or "").strip(),
        (order.district or "").strip(),
        (order.postal_code or "").strip(),
    ]
    if not any(parts) and address is not None:
        parts = [
            (address.address or "").strip(),
            (address.city or "").strip(),
            (address.district or "").strip(),
            (address.postal_code or "").strip(),
        ]
    delivery_address = ", ".join(part for part in parts if part)

    return _clean(name), _clean(phone), _clean(delivery_address)


def _build_text(order):
    """Compose the HTML-formatted Telegram alert for a newly placed order."""
    currency = getattr(settings, "CURRENCY", "৳")
    e = escape  # every dynamic value is escaped — message stays valid HTML

    name, phone, delivery_address = _customer_info(order)
    items = list(order.items.select_related("variation"))

    lines = [
        "🛒 <b>NEW ORDER RECEIVED</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"📦 <b>Order ID:</b> {e(order.order_number)}",
        f"🕒 {e(_order_time(order))}",
        "",
        "👤 <b>CUSTOMER DETAILS</b>",
        f"• <b>Name:</b> {e(name)}",
        f"• <b>Phone:</b> {e(phone)}",
        f"• <b>Address:</b> {e(delivery_address)}",
        "",
        f"🛍 <b>ORDER ITEMS</b> ({len(items)})",
    ]
    if not items:
        lines.append("• No items")
    for index, item in enumerate(items, start=1):
        label = e(item.product_name)
        variation = item.variation
        if variation is not None:
            label += f" ({e(variation.name)}: {e(variation.value)})"
        lines.append(f"{index}. {label}")
        lines.append(
            f"    {currency}{_money(item.unit_price)} × {item.quantity}"
            f" = {currency}{_money(item.line_total)}"
        )

    lines += [
        "",
        "💰 <b>PAYMENT SUMMARY</b>",
        f"• Subtotal: {currency}{_money(order.subtotal)}",
    ]
    if order.discount and order.discount > 0:
        coupon = f" ({e(order.coupon_code)})" if (order.coupon_code or "").strip() else ""
        lines.append(f"• Discount: -{currency}{_money(order.discount)}{coupon}")
    lines += [
        f"• Delivery Charge: {currency}{_money(order.shipping_charge)}",
        f"• <b>Total Amount: {currency}{_money(order.total)}</b>",
        "",
        "💳 <b>PAYMENT &amp; STATUS</b>",
        f"• Payment Method: {e(order.get_payment_method_display())}",
        f"• Payment Status: {e(_humanize(order.payment_status))}",
        f"• Order Status: {e(order.get_status_display())}",
    ]
    if (order.transaction_id or "").strip():
        lines.append(f"• Transaction ID: {e(order.transaction_id.strip())}")
    notes = (order.notes or "").strip()
    if notes:
        lines += ["", f"📝 <b>Notes:</b> {e(notes)}"]
    return "\n".join(lines)


def _plain_text(html_text):
    """Strip the generated markup so the alert can be resent without parse_mode."""
    return unescape(re.sub(r"<[^>]+>", "", html_text))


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

        text = _build_text(order)
        try:
            if _send_message(token, chat_id, text, parse_mode="HTML"):
                return True
        except Exception:
            logger.warning("Telegram HTML alert failed for order %s", order_pk, exc_info=True)
        # Last resort: the same message without markup, so a rejected parse
        # mode can never silence the alert entirely.
        try:
            return _send_message(token, chat_id, _plain_text(text))
        except Exception:
            return False
    except Exception:
        # Telegram is a convenience — never let it break order placement.
        logger.warning("Telegram order alert failed for order %s", order_pk, exc_info=True)
        return False
