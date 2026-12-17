"""Template tags for the storefront bilingual system (see core/translations.py)."""
import re

from django import template
from django.template.base import FilterExpression
from django.utils.safestring import mark_safe

from core.i18n_local import get_lang
from core.translations import TRANSLATIONS

register = template.Library()


def _lookup(text):
    lang = get_lang()
    if lang != "bn":
        return text
    return TRANSLATIONS.get(text, text)


class TrNode(template.Node):
    """Renders its nodelist, then swaps the stripped text for the Bangla value.

    Supports inline variables: {% tr n=products.paginator.count %}...{n}...{% endtr %}
    → the {n} token is replaced with the rendered value before lookup.
    """

    def __init__(self, nodelist, vars_):
        self.nodelist = nodelist
        self.vars = vars_  # list of (token, FilterExpression)

    def render(self, context):
        text = self.nodelist.render(context).strip()
        resolved = {}
        for token, expr in self.vars:
            try:
                resolved[token] = str(expr.resolve(context))
            except Exception:
                resolved[token] = ""
        # Look up the tokenized text first, THEN substitute — the Bangla
        # value keeps the {token} placeholders intact.
        translated = _lookup(text)
        for token, value in resolved.items():
            translated = translated.replace("{" + token + "}", value)
        return translated


@register.tag
def tr(parser, token):
    """{% tr %}Add to Cart{% endtr %} — translate a static template string."""
    bits = token.split_contents()[1:]
    vars_ = []
    for bit in bits:
        if "=" not in bit:
            raise template.TemplateSyntaxError("'tr' expects key=value arguments")
        key, expr = bit.split("=", 1)
        vars_.append((key, FilterExpression(expr, parser)))
    nodelist = parser.parse(("endtr",))
    parser.delete_first_token()
    return TrNode(nodelist, vars_)


@register.filter
def tr(value):
    """{{ order.get_status_display|tr }} — translate a dynamic value."""
    return _lookup(str(value))


@register.filter
def subtract(value, arg):
    """{{ 500|subtract:cart.subtotal }} — remaining amount to a milestone."""
    try:
        return int(value) - int(arg)
    except (TypeError, ValueError):
        return value


# Known Django form-error phrases → Bangla, replaced inline
_ERROR_PHRASES = {
    "This field is required.": "এই ঘরটি পূরণ করা আবশ্যক।",
    "Enter a valid email address.": "সঠিক ইমেইল ঠিকানা লিখুন।",
    "Enter a valid phone number.": "সঠিক ফোন নম্বর লিখুন।",
    "A user with that username already exists.": "এই ইউজারনেম দিয়ে আগেই অ্যাকাউন্ট আছে।",
    "The two password fields didn’t match.": "দুটি পাসওয়ার্ড মিলছে না।",
    "The two password fields didn't match.": "দুটি পাসওয়ার্ড মিলছে না।",
    "This password is too short. It must contain at least 8 characters.": "পাসওয়ার্ড খুব ছোট — কমপক্ষে ৮ অক্ষর দিন।",
    "This password is too common.": "পাসওয়ার্ডটি খুব সাধারণ।",
    "This password is entirely numeric.": "পাসওয়ার্ডে শুধু সংখ্যা থাকতে পারবে না।",
    "Please enter a correct username and password. Note that both fields may be case-sensitive.": "সঠিক ইউজারনেম ও পাসওয়ার্ড দিন (বড়-ছোট হাতের অক্ষর খেয়াল করুন)।",
    "An account with this email already exists. Try signing in instead.": "এই ইমেইলে ইতিমধ্যে একটি অ্যাকাউন্ট আছে। সাইন ইন করে দেখুন।",
    "The password is too similar to the email address.": "পাসওয়ার্ডটি ইমেইল ঠিকানার সাথে খুব মিলে যাচ্ছে।",
    "The password is too similar to the first name.": "পাসওয়ার্ডটি নামের সাথে খুব মিলে যাচ্ছে।",
    "The password is too similar to the last name.": "পাসওয়ার্ডটি পদবির সাথে খুব মিলে যাচ্ছে।",
    "No account found with this email address.": "এই ইমেইল দিয়ে কোনো অ্যাকাউন্ট পাওয়া যায়নি।",
    "Too many requests from this device. Please try again later.": "এই ডিভাইস থেকে অনেকবার অনুরোধ করা হয়েছে। কিছুক্ষণ পর আবার চেষ্টা করুন।",
    "Too many codes were requested for this email. Please try again later.": "এই ইমেইলের জন্য অনেকবার কোড নেওয়া হয়েছে। পরে আবার চেষ্টা করুন।",
    "We couldn't send the email right now. Please try again later.": "এখন ইমেইল পাঠানো যায়নি। কিছুক্ষণ পর আবার চেষ্টা করুন।",
    "Too many registration attempts from this device. Please try again later.": "এই ডিভাইস থেকে অনেকবার রেজিস্ট্রেশনের চেষ্টা হয়েছে। কিছুক্ষণ পর আবার চেষ্টা করুন।",
    "Too many sign-in attempts from this device. Please wait a few minutes.": "এই ডিভাইস থেকে অনেকবার সাইন ইনের চেষ্টা হয়েছে। কয়েক মিনিট অপেক্ষা করুন।",
    "Too many attempts. Please wait a few minutes.": "অনেকবার চেষ্টা হয়েছে। কয়েক মিনিট অপেক্ষা করুন।",
}


@register.filter
def tr_html(value):
    """Translate known English phrases inside an HTML blob (e.g. form errors)."""
    if get_lang() != "bn":
        return value
    html = str(value)
    for en, bn in _ERROR_PHRASES.items():
        html = html.replace(en, bn)
    return mark_safe(html)
