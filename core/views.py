"""Core views: home, about, contact, newsletter, FAQ, privacy."""
from django.shortcuts import render, redirect
from django.contrib import messages
from django.core.cache import cache
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator

from core.models import Banner, Testimonial, ContactMessage, NewsletterSubscriber
from store.models import Product

# Admin-editable home sections change rarely — cache them so the most-visited
# page skips 6 DB round trips per load (a remote DB like Neon pays ~150-300ms
# network latency PER query; warm cache = 0). Admin edits show up within a
# minute; the paginated product collection below always stays live.
HOME_SECTIONS_TTL = 60  # seconds


def set_language(request):
    """Switch storefront language (en/bn) — stored in the session, then
    redirect back to the page the visitor came from. GET-only on purpose:
    the switcher is plain links, so no CSRF handshake is needed."""
    lang = request.GET.get("lang", "en")
    if lang not in ("en", "bn"):
        lang = "en"
    request.session["lang"] = lang

    nxt = request.GET.get("next") or "/"
    # open-redirect guard: only same-site paths are allowed back
    if not nxt.startswith("/") or nxt.startswith("//"):
        nxt = "/"
    return redirect(nxt)


def home(request):
    """Home page — featured, new arrivals, best sellers, trending, banners
    plus the full paginated product collection.

    The six rarely-changing sections are served from a 60s cache (evaluated
    lists, so a cache hit runs zero queries); the paginated collection is
    always live so browsing reflects the database immediately.
    """
    sections = cache.get("home_sections")
    if sections is None:
        sections = {
            "banners": list(Banner.objects.filter(is_active=True)[:5]),
            "featured": list(
                Product.objects.filter(is_featured=True, is_active=True)
                .select_related("category")[:8]
            ),
            "new_arrivals": list(
                Product.objects.filter(is_active=True)
                .select_related("category")
                .order_by("-created_at")[:8]
            ),
            "best_sellers": list(
                Product.objects.filter(is_best_seller=True, is_active=True)
                .select_related("category")[:8]
            ),
            "trending": list(
                Product.objects.filter(is_trending=True, is_active=True)
                .select_related("category")[:8]
            ),
            "testimonials": list(Testimonial.objects.filter(is_active=True)[:4]),
        }
        cache.set("home_sections", sections, HOME_SECTIONS_TTL)

    # Full handmade collection — browsable directly on the home page
    all_products = Product.objects.filter(is_active=True).select_related("category").order_by("-created_at")
    paginator = Paginator(all_products, 12)
    products_page = paginator.get_page(request.GET.get("page"))

    context = {
        **sections,
        "products_page": products_page,
        "total_products": paginator.count,
    }
    return render(request, "core/home.html", context)


def about(request):
    """About page — story, mission, values."""
    return render(request, "core/about.html")


def contact(request):
    """Contact page with form + info."""
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        subject = request.POST.get("subject", "").strip()
        message = request.POST.get("message", "").strip()
        if name and email and subject and message:
            ContactMessage.objects.create(
                name=name, email=email, subject=subject, message=message
            )
            messages.success(request, "Thank you! Your message has been received. We'll get back to you soon.")
            return redirect("core:contact")
        messages.error(request, "Please fill in all fields.")

    return render(request, "core/contact.html")


def faq(request):
    """FAQ page — bilingual (English + Bangla) question/answer pairs."""
    from django.conf import settings as dj_settings

    thr = dj_settings.FREE_SHIPPING_THRESHOLD
    faqs = [
        {"q": "How long does delivery take?", "a": "Inside Dhaka: 1-2 days. Outside Dhaka: 2-4 days via courier.",
         "q_bn": "ডেলিভারিতে কত সময় লাগে?", "a_bn": "ঢাকার ভেতরে: ১–২ দিন। ঢাকার বাইরে: কুরিয়ারে ২–৪ দিন।"},
        {"q": "What payment methods do you accept?", "a": "Cash on Delivery, bKash, and Nagad. SSLCommerz coming soon.",
         "q_bn": "কোন কোন পেমেন্ট মেথড গ্রহণ করেন?", "a_bn": "ক্যাশ অন ডেলিভারি, bKash ও Nagad। SSLCommerz শিগগিরই আসছে।"},
        {"q": "Are products really handmade?", "a": "Yes! Every item is handcrafted with love by skilled artisans.",
         "q_bn": "প্রোডাক্টগুলো কি সত্যিই হ্যান্ডমেড?", "a_bn": "জি! প্রতিটি জিনিস দক্ষ কারিগররা ভালোবাসা দিয়ে হাতে তৈরি করেন।"},
        {"q": "Can I customize a product?", "a": "Many items can be customized. Contact us with your requirements.",
         "q_bn": "প্রোডাক্ট কাস্টমাইজ করা যায়?", "a_bn": "অনেক জিনিস কাস্টমাইজ করা যায়। আপনার পছন্দ জানিয়ে যোগাযোগ করুন।"},
        {"q": "What is your return policy?", "a": "Returns accepted within 7 days for damaged or incorrect items.",
         "q_bn": "রিটার্ন পলিসি কী?", "a_bn": "ক্ষতিগ্রস্ত বা ভুল পণ্যের ক্ষেত্রে ৭ দিনের মধ্যে রিটার্ন গ্রহণযোগ্য।"},
        {"q": "Do you offer free shipping?", "a": f"Yes, on orders over ৳{thr} inside Bangladesh.",
         "q_bn": "ফ্রি শিপিং আছে কি?", "a_bn": f"জি, বাংলাদেশের ভেতরে ৳{thr}+ অর্ডারে ফ্রি শিপিং।"},
        {"q": "How do I track my order?", "a": "Log into your account and visit My Orders to see live status.",
         "q_bn": "অর্ডার কীভাবে ট্র্যাক করব?", "a_bn": "অ্যাকাউন্টে লগ ইন করে My Orders-এ লাইভ স্ট্যাটাস দেখুন।"},
        {"q": "Can I cancel my order?", "a": "Yes, before it ships. Contact us immediately with your order number.",
         "q_bn": "অর্ডার বাতিল করা যায়?", "a_bn": "জি, শিপ হওয়ার আগে পর্যন্ত। অর্ডার নম্বরসহ এখনই যোগাযোগ করুন।"},
        {"q": "Where are you based?", "a": "Our studio is in Dhaka, Bangladesh — and we deliver all over the country.",
         "q_bn": "আপনাদের অবস্থান কোথায়?", "a_bn": "আমাদের স্টুডিও ঢাকায় — আর ডেলিভারি সারা দেশে।"},
        {"q": "How can I contact you?", "a": "Call or WhatsApp +880 1338136424, message us on Facebook, or email md.alfahim.fuyad@gmail.com — we usually reply within minutes.",
         "q_bn": "যোগাযোগ করব কীভাবে?", "a_bn": "কল বা WhatsApp +880 1338136424, ফেসবুকে মেসেজ, বা ইমেইল md.alfahim.fuyad@gmail.com — সাধারণত কয়েক মিনিটেই উত্তর দিই।"},
    ]
    return render(request, "core/faq.html", {"faqs": faqs})


def privacy(request):
    """Privacy policy page."""
    return render(request, "core/privacy.html")


def terms(request):
    """Terms & conditions page."""
    return render(request, "core/terms.html")


@require_http_methods(["POST"])
def newsletter_subscribe(request):
    """Newsletter subscription — lightweight POST handler."""
    email = request.POST.get("email", "").strip().lower()
    if not email or "@" not in email:
        messages.error(request, "Please enter a valid email address.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    _, created = NewsletterSubscriber.objects.get_or_create(
        email=email, defaults={"is_active": True}
    )
    if created:
        messages.success(request, "Subscribed! Watch your inbox for craft inspiration.")
    else:
        messages.info(request, "You're already subscribed.")
    return redirect(request.META.get("HTTP_REFERER", "/"))
