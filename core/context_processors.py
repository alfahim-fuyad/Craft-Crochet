"""Context processor exposing site settings globally to templates."""
import json

from django.conf import settings
from django.core.cache import cache

from core.models import SiteSettings
from core.translations import TRANSLATIONS
from core.i18n_local import set_lang

# Store settings + navbar categories change rarely — cache them so every
# page skip two DB round trips (was: 1 SiteSettings query + 1 categories
# query on EVERY request, plus a row hydration for each category).
SITE_CONTEXT_TTL = 300  # seconds

# Default rotating announcement messages — admin can override/edit them by
# putting pipe-separated ("|") messages in SiteSettings → announcement_text.
# Aligned with the Special Shopping Rewards program:
#   ৳500+  → FREE Key Ring · ৳1,000+ → FREE Key Ring + FREE Delivery
DEFAULT_ANNOUNCEMENTS = [
    "Orders over ৳500 get a FREE Key Ring 🎁",
    "FREE Delivery on Orders over ৳1,000 🚚",
    "Handmade Goods, Made with Love",
    "Cash on Delivery Available All Over Bangladesh",
    "New Handmade Arrivals Every Week",
]


def _build_announcements(announcement):
    """Split the announcement text into a list of rotating messages.

    Pipe-separated ("|") messages rotate. The legacy single default message
    is treated as unconfigured and replaced by the full default set, so the
    bar rotates out of the box.
    """
    text = (announcement or "").strip()
    if text == "Free Shipping on Orders Over ৳1000!":
        return DEFAULT_ANNOUNCEMENTS
    parts = [m.strip() for m in text.split("|") if m.strip()]
    return parts or DEFAULT_ANNOUNCEMENTS


def _build_messenger_url(facebook_url):
    """Derive a m.me deep link from the configured Facebook page URL."""
    fb = (facebook_url or "").strip()
    if not fb:
        return ""
    if "profile.php?id=" in fb:
        return "https://m.me/" + fb.split("profile.php?id=")[-1].split("&")[0]
    if "facebook.com/" in fb:
        return "https://m.me/" + fb.rstrip("/").split("facebook.com/")[-1]
    return fb


def _get_site_config():
    """SiteSettings singleton from cache (5 min TTL)."""
    cfg = cache.get("site_settings")
    if cfg is None:
        try:
            cfg = SiteSettings.load()
        except Exception:
            cfg = None
        cache.set("site_settings", cfg, SITE_CONTEXT_TTL)
    return cfg


def _get_popular_categories():
    """Top-level active categories (cached model instances, 6 rows max)."""
    cats = cache.get("popular_categories")
    if cats is None:
        from store.models import Category as StoreCategory

        cats = list(
            StoreCategory.objects.filter(is_active=True, parent__isnull=True)[:6]
        )
        cache.set("popular_categories", cats, SITE_CONTEXT_TTL)
    return cats


def site_context(request):
    """Lightweight global context — cached on SiteSettings singleton."""
    cfg = _get_site_config()

    if cfg:
        store_name = cfg.store_name
        tagline = cfg.tagline
        phone = cfg.phone
        email = cfg.email
        facebook_url = cfg.facebook_url
        free_shipping_threshold = cfg.free_shipping_threshold
        announcement = cfg.announcement_text
    else:
        store_name = settings.SITE_NAME
        tagline = settings.SITE_TAGLINE
        phone = settings.SITE_PHONE
        email = settings.SITE_EMAIL
        facebook_url = settings.SITE_FACEBOOK
        free_shipping_threshold = settings.FREE_SHIPPING_THRESHOLD
        announcement = "Free Shipping on Orders Over ৳500!"

    popular_categories = _get_popular_categories()

    lang = request.session.get("lang", "en")
    if lang not in ("en", "bn"):
        lang = "en"
    set_lang(lang)  # thread-local for the tr/tr_html template filters
    announcement_messages = _build_announcements(announcement)
    if lang == "bn":
        announcement_messages = [TRANSLATIONS.get(m, m) for m in announcement_messages]

    return {
        "store_name": store_name,
        "tagline": tagline,
        "site_phone": phone,
        "site_email": email,
        "facebook_url": facebook_url,
        "currency": settings.CURRENCY,
        "free_shipping_threshold": free_shipping_threshold,
        "announcement_text": announcement,
        "announcement_messages": announcement_messages,
        "messenger_url": _build_messenger_url(facebook_url),
        "popular_categories": popular_categories,
        "whatsapp_number": settings.SITE_WHATSAPP,
        "google_oauth": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
        "LANG": lang,
        "cdn_url": getattr(settings, "CDN_URL", ""),
        "i18n_js": _cached_i18n_js(lang, free_shipping_threshold, phone),
    }


# Strings the front-end JavaScript needs (toasts + chat widget), rendered
# server-side for the current language — no extra JS requests, no flicker.
_TOAST_FALLBACKS = {
    "en": {"addedToCart": "Added to cart.", "notAdded": "Could not add to cart.",
           "addedWishlist": "Added to wishlist.", "removedWishlist": "Removed from wishlist.",
           "inWishlist": "In Your Wishlist", "addWishlist": "Add to Wishlist",
           "qtyMax": "Only %s in stock."},
    "bn": {"addedToCart": "কার্টে যোগ হয়েছে।", "notAdded": "কার্টে যোগ করা যায়নি।",
           "addedWishlist": "উইশলিস্টে যোগ হয়েছে।", "removedWishlist": "উইশলিস্ট থেকে বাদ দেওয়া হয়েছে।",
           "inWishlist": "উইশলিস্টে আছে", "addWishlist": "উইশলিস্টে যোগ করুন",
           "qtyMax": "স্টকে মাত্র %sটি।"},
}


def _build_i18n_js(lang, free_ship, phone):
    import copy

    out = copy.deepcopy(_TOAST_FALLBACKS[lang])
    out["lang"] = lang
    # Server-returned messages → Bangla (regex patterns handled client-side
    # for the ones with a product name / count inside).
    if lang == "bn":
        out["toastMap"] = {
            "Removed from wishlist.": "উইশলিস্ট থেকে বাদ দেওয়া হয়েছে।",
            "Added to wishlist.": "উইশলিস্টে যোগ হয়েছে।",
        }
        out["toastPatterns"] = [
            ["^(.+) added to cart\\.$", "$1 কার্টে যোগ হয়েছে।"],
            ["^Only (\\d+) in stock\\.$", "স্টকে মাত্র $1টি।"],
        ]
    else:
        out["toastMap"] = {}
        out["toastPatterns"] = []
    out["chat"] = CHAT_STRINGS[lang](free_ship, phone)
    return out


def _chat_strings_en(free_ship, phone):
    return {
        "title": "Need help?",
        "subtitle": "We usually reply within minutes",
        "placeholder": "Type your message...",
        "send": "Send",
        "messenger": "Continue on Messenger",
        "welcome": "Hello! 👋 I'm Ema's little helper. Ask me about shipping, orders, payments or our handmade collection.",
        "quick": {"shipping": "Shipping Info", "track": "Track My Order", "cod": "Cash on Delivery",
                  "human": "Talk to a Human", "offers": "Offers & Discounts",
                  "returns": "Return Policy", "products": "Handmade Products"},
        "answers": {
            "shipping": "We deliver all over Bangladesh via trusted couriers 🚚\n• FREE shipping on orders over ৳" + str(free_ship) + "\n• Standard delivery: 2–4 working days\n• Delivery charge depends on your area",
            "track": "You can track your order from My Account → My Orders 📦\nOr reply here with your order number (e.g. #1024) and our team will check it for you.",
            "cod": "Yes! Cash on Delivery is available all over Bangladesh 💵\nYou can also pay online at checkout (bKash / Nagad / card, depending on availability).",
            "returns": "If a product arrives damaged or isn't what you ordered, contact us within 7 days of delivery and we'll replace it or refund you — no hassle. 🤝",
            "offers": "Use code CRAFT15 at checkout for 15% OFF orders above ৳500 🎁\nNew offers are also announced on our Facebook page.",
            "products": "We have 6 handmade categories — crochet flowers, bags, home decor, toys, clothing and earrings 🧶\nBrowse them from the Shop menu, or ask me about any specific item!",
            "human": "Sure! Our team is one tap away 👇\n• Tap \"Continue on Messenger\" below\n• Or call / WhatsApp: " + str(phone) + "\nWe usually reply within minutes.",
            "greet": "Hello! 👋 How can we help you today? Ask me about shipping, orders, payments or our handmade collection.",
            "thanks": "You're most welcome! 💚 If you need anything else, just ask — we're happy to help.",
            "fallback": "Thanks for your message! 💚 For anything specific our team is one tap away — \"Continue on Messenger\" below or call " + str(phone) + ".\nMeanwhile you can ask me about shipping, orders, payments or products.",
        },
    }


def _chat_strings_bn(free_ship, phone):
    return {
        "title": "সাহায্য লাগবে?",
        "subtitle": "সাধারণত কয়েক মিনিটেই উত্তর দিই",
        "placeholder": "আপনার বার্তা লিখুন...",
        "send": "পাঠান",
        "messenger": "মেসেঞ্জারে চালিয়ে যান",
        "welcome": "হ্যালো! 👋 আমি ইমার সহকারী। শিপিং, অর্ডার, পেমেন্ট বা হ্যান্ডমেড পণ্য নিয়ে যেকোনো প্রশ্ন করুন।",
        "quick": {"shipping": "শিপিং তথ্য", "track": "অর্ডার ট্র্যাক", "cod": "ক্যাশ অন ডেলিভারি",
                  "human": "মানুষের সাথে কথা", "offers": "অফার ও ডিসকাউন্ট",
                  "returns": "রিটার্ন পলিসি", "products": "হ্যান্ডমেড প্রোডাক্ট"},
        "answers": {
            "shipping": "আমরা সারা বাংলাদেশে বিশ্বস্ত কুরিয়ারে ডেলিভারি করি 🚚\n• ৳" + str(free_ship) + "+ অর্ডারে ফ্রি শিপিং\n• সাধারণ ডেলিভারি: ২–৪ কর্মদিবস\n• ডেলিভারি চার্জ আপনার এলাকার ওপর নির্ভর করে",
            "track": "My Account → My Orders থেকে অর্ডার ট্র্যাক করতে পারবেন 📦\nঅথবা এখানে অর্ডার নম্বর লিখুন (যেমন #1024) — আমাদের টিম দেখে জানাবে।",
            "cod": "হ্যাঁ! সারা বাংলাদেশে ক্যাশ অন ডেলিভারি আছে 💵\nচাইলে চেকআউটে অনলাইনেও পেমেন্ট করা যায় (bKash / Nagad / কার্ড)।",
            "returns": "পণ্য ক্ষতিগ্রস্ত হয়ে পৌঁছালে বা অর্ডার করা জিনিস না মিললে ডেলিভারির ৭ দিনের মধ্যে জানান — বদলে দেব বা টাকা ফেরত দেব। 🤝",
            "offers": "চেকআউটে CRAFT15 কোড ব্যবহার করলে ৳500+ অর্ডারে ১৫% ছাড় 🎁\nনতুন অফারের খবর আমাদের ফেসবুক পেজে জানানো হয়।",
            "products": "আমাদের ৬টি হ্যান্ডমেড ক্যাটাগরি — ক্রোশে ফুল, ব্যাগ, হোম ডেকর, খেলনা, পোশাক ও দুল 🧶\nশপ মেনু থেকে দেখুন, বা কোনো নির্দিষ্ট জিনিস নিয়ে জিজ্ঞেস করুন!",
            "human": "অবশ্যই! আমাদের টিম এক ট্যাপ দূরে 👇\n• নিচের \"মেসেঞ্জারে চালিয়ে যান\" চাপুন\n• অথবা কল / WhatsApp: " + str(phone) + "\nসাধারণত কয়েক মিনিটেই উত্তর দিই।",
            "greet": "হ্যালো! 👋 আজ কীভাবে সাহায্য করতে পারি? শিপিং, অর্ডার, পেমেন্ট বা হ্যান্ডমেড কালেকশন নিয়ে জিজ্ঞেস করুন।",
            "thanks": "আপনাকেও ধন্যবাদ! 💚 আর কিছু লাগলে জিজ্ঞেস করুন — সাহায্য করতে পেরে ভালো লাগবে।",
            "fallback": "আপনার বার্তার জন্য ধন্যবাদ! 💚 নির্দিষ্ট কিছু জানতে আমাদের টিম এক ট্যাপ দূরে — নিচে \"মেসেঞ্জারে চালিয়ে যান\" চাপুন বা কল করুন " + str(phone) + "।\nএর মধ্যে শিপিং, অর্ডার, পেমেন্ট বা প্রোডাক্ট নিয়ে জিজ্ঞেস করতে পারেন।",
        },
    }


CHAT_STRINGS = {"en": _chat_strings_en, "bn": _chat_strings_bn}


def _cached_i18n_js(lang, free_ship, phone):
    """Cached JSON blob the front-end needs (toasts + chat strings).

    Building the dict (deepcopy + string concatenation) and json.dumps on
    every request is pure CPU waste — the result only changes when the
    language or the store settings change, so the blob is cached keyed by
    exactly those values (no manual invalidation needed). The variable parts
    go through a short hash so the key stays cache-backend safe (no spaces /
    '+' from the phone number).
    """
    import hashlib

    suffix = hashlib.md5(f"{free_ship}_{phone}".encode()).hexdigest()[:10]
    key = f"i18n_js_{lang}_{suffix}"
    blob = cache.get(key)
    if blob is None:
        blob = json.dumps(_build_i18n_js(lang, free_ship, phone))
        cache.set(key, blob, SITE_CONTEXT_TTL)
    return blob
