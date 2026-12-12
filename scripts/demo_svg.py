"""Demo product images — generates professional SVG art per product.

Called by seed_data.py after products are created, and runnable standalone:
    PYTHONPATH=. python3 scripts/demo_svg.py

Each product gets a 600x600 SVG: pastel gradient background, subtle stitch
pattern, and a hand-drawn style icon matching its category. Two gallery
variants are added per product so the detail page looks complete.
"""
import colorsys
import hashlib
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "craft_crochet.settings")
django.setup()

SIZE = 600

# Pastel palette sets: (bg_a, bg_b, accent, dark)
PALETTES = [
    ("#fbe4ec", "#f4c9d8", "#e5748f", "#8c3b52"),
    ("#f7efe2", "#ebd9bd", "#c9a35c", "#7a5b2e"),
    ("#fdf3d7", "#f6e2a6", "#dfae2b", "#8a6a1c"),
    ("#efe9f9", "#dccfef", "#9b7ec9", "#5b4479"),
    ("#e3f2ec", "#cae5d8", "#3f9a72", "#2c5e46"),
    ("#e5eef9", "#d0e0f2", "#5b8ecb", "#35567c"),
    ("#fdeae3", "#f6d0bf", "#e78a67", "#8a4a32"),
]


def _palette(slug):
    h = int(hashlib.md5(slug.encode()).hexdigest(), 16)
    return PALETTES[h % len(PALETTES)]


def _stitch_pattern(accent):
    """Scattered small v-stitches across the canvas."""
    dots = []
    step, row = 46, 0
    for y in range(30, SIZE, step):
        offset = (step // 2) if row % 2 else 0
        for x in range(30 + offset, SIZE, step):
            dots.append(
                f'<path d="M{x - 6} {y} L{x} {y + 6} L{x + 6} {y}" stroke="{accent}" '
                f'stroke-width="3.5" stroke-linecap="round" fill="none" opacity="0.10"/>'
            )
        row += 1
    return "".join(dots)


def _flower(cx, cy, petal, core, n=8):
    petals = []
    for i in range(n):
        a = (360 / n) * i
        petals.append(
            f'<ellipse cx="{cx}" cy="{cy - 34}" rx="16" ry="30" fill="{petal}" '
            f'transform="rotate({a} {cx} {cy})" opacity="0.95"/>'
        )
    return "".join(petals) + f'<circle cx="{cx}" cy="{cy}" r="17" fill="{core}"/>'


def _icon_flowers(a, d):
    parts = [
        '<path d="M255 470 C250 400 255 340 300 300" stroke="#5e8a5e" stroke-width="9" fill="none" stroke-linecap="round"/>',
        '<path d="M300 470 C300 420 300 350 300 310" stroke="#6d9a6d" stroke-width="9" fill="none" stroke-linecap="round"/>',
        '<path d="M345 470 C350 400 345 340 300 300" stroke="#517d51" stroke-width="9" fill="none" stroke-linecap="round"/>',
        '<path d="M258 380 C230 370 215 350 212 332 C238 334 258 352 258 380 Z" fill="#6d9a6d"/>',
        '<path d="M342 380 C370 370 385 350 388 332 C362 334 342 352 342 380 Z" fill="#517d51"/>',
        _flower(255, 285, a, d),
        _flower(345, 285, d, a),
        _flower(300, 245, a, "#fff", n=8),
        '<path d="M225 470 L375 470 L358 520 L242 520 Z" fill="{}" opacity="0.9"/>'.format(d),
        '<path d="M225 470 L375 470 L368 490 L232 490 Z" fill="#fff" opacity="0.35"/>',
    ]
    return "".join(parts)


def _icon_bag(a, d):
    return "".join([
        '<path d="M225 180 C240 120 360 120 375 180" stroke="{}" stroke-width="12" fill="none" stroke-linecap="round"/>'.format(d),
        '<path d="M185 230 L415 230 L395 490 Q300 515 205 490 Z" fill="{}"/>'.format(a),
        '<path d="M185 230 L415 230 L410 292 L190 292 Z" fill="{}" opacity="0.35"/>'.format(d),
        '<path d="M225 320 L245 460 M270 320 L285 460 M315 320 L310 460 M355 320 L340 460" stroke="#fff" stroke-width="7" stroke-linecap="round" opacity="0.4" fill="none"/>',
        '<circle cx="300" cy="330" r="26" fill="{}"/>'.format(d),
        '<path d="M292 330 L298 336 L310 322" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
    ])


def _icon_decor(a, d):
    strands = []
    for i, x in enumerate(range(230, 371, 20)):
        ln = 130 + (55 - abs(i - 3) * 16)
        strands.append(f'<path d="M{x} 250 L{x} {250 + ln}" stroke="{a if i % 2 else d}" stroke-width="9" stroke-linecap="round"/>')
        if i % 2 == 0:
            strands.append(f'<circle cx="{x}" cy="{268 + ln}" r="9" fill="{d}"/>')
    return "".join([
        '<rect x="200" y="228" width="200" height="18" rx="9" fill="{}"/>'.format(d),
        *strands,
        '<path d="M230 250 L370 250" stroke="{}" stroke-width="0"/>'.format(d),
        '<path d="M212 470 C270 430 330 430 388 470 L388 490 C330 455 270 455 212 490 Z" fill="{}" opacity="0.8"/>'.format(a),
    ])


def _icon_toy(a, d):
    return "".join([
        '<ellipse cx="245" cy="205" rx="26" ry="60" fill="{}" transform="rotate(-12 245 205)"/>'.format(a),
        '<ellipse cx="355" cy="205" rx="26" ry="60" fill="{}" transform="rotate(12 355 205)"/>'.format(a),
        '<ellipse cx="245" cy="205" rx="13" ry="38" fill="#f3cfd3" transform="rotate(-12 245 205)"/>',
        '<ellipse cx="355" cy="205" rx="13" ry="38" fill="#f3cfd3" transform="rotate(12 355 205)"/>',
        '<circle cx="300" cy="320" r="105" fill="{}"/>'.format(a),
        '<circle cx="266" cy="305" r="11" fill="{}"/>'.format(d),
        '<circle cx="334" cy="305" r="11" fill="{}"/>'.format(d),
        '<path d="M282 345 Q300 362 318 345" stroke="{}" stroke-width="8" fill="none" stroke-linecap="round"/>'.format(d),
        '<ellipse cx="252" cy="345" rx="12" ry="8" fill="#f3cfd3"/>',
        '<ellipse cx="348" cy="345" rx="12" ry="8" fill="#f3cfd3"/>',
        '<path d="M215 430 L385 430 L365 500 L235 500 Z" fill="{}"/>'.format(d),
        '<path d="M235 445 L365 445" stroke="#fff" stroke-width="6" opacity="0.35" stroke-linecap="round"/>',
    ])


def _icon_clothing(a, d):
    return "".join([
        '<path d="M205 330 C205 235 395 235 395 330 L395 400 C395 430 205 430 205 400 Z" fill="{}"/>'.format(a),
        '<rect x="205" y="330" width="190" height="42" rx="12" fill="{}"/>'.format(d),
        '<path d="M232 351 L232 368 M268 351 L268 368 M304 351 L304 368 M340 351 L340 368 M376 351 L376 368" stroke="#fff" stroke-width="7" opacity="0.45" stroke-linecap="round"/>',
        '<path d="M232 260 L232 320 M268 252 L268 312 M304 248 L304 308 M340 252 L340 312 M376 260 L376 320" stroke="#fff" stroke-width="6" opacity="0.3" stroke-linecap="round"/>',
        '<circle cx="300" cy="212" r="30" fill="{}"/>'.format(d),
        '<circle cx="288" cy="204" r="10" fill="#fff" opacity="0.4"/>',
    ])


def _icon_earrings(a, d):
    def one(cx):
        return "".join([
            f'<circle cx="{cx}" cy="255" r="34" fill="none" stroke="{a}" stroke-width="14"/>',
            f'<circle cx="{cx}" cy="255" r="12" fill="{d}"/>',
            f'<path d="M{cx} 292 L{cx} 330 M{cx - 14} 292 L{cx - 14} 316 M{cx + 14} 292 L{cx + 14} 316" stroke="{d}" stroke-width="7" stroke-linecap="round" fill="none"/>',
            f'<path d="M{cx} 330 L{cx} 352" stroke="{a}" stroke-width="7" stroke-linecap="round"/>',
            f'<circle cx="{cx}" cy="362" r="10" fill="{d}"/>',
        ])
    return "".join([
        '<path d="M300 130 C300 165 300 180 300 190" stroke="{}" stroke-width="8" fill="none" stroke-linecap="round"/>'.format(d),
        one(238), one(362),
    ])


ICONS = {
    "flower": _icon_flowers,
    "bag": _icon_bag,
    "decor": _icon_decor,
    "toy": _icon_toy,
    "clothing": _icon_clothing,
    "earrings": _icon_earrings,
}

CATEGORY_ICON = [
    ("flower", ("flowers", "bouquet", "bloom", "peony", "rose", "sunflower", "lavender")),
    ("bag", ("bag", "tote", "pouch", "purse")),
    ("decor", ("decor", "hanging", "coaster", "runner", "vase", "basket", "keychain")),
    ("toy", ("toy", "amigurumi", "bunny", "bear", "doll", "owl")),
    ("clothing", ("hat", "beanie", "scarf", "headband", "wear", "shawl", "mitten")),
    ("earrings", ("earring", "earrings")),
]


def _icon_key(slug, category):
    text = (slug + " " + category).lower()
    for key, words in CATEGORY_ICON:
        if any(w in text for w in words):
            return key
    return "decor"


def generate_svg(slug, category):
    bg_a, bg_b, accent, dark = _palette(slug)
    icon = ICONS[_icon_key(slug, category)](accent, dark)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" width="{SIZE}" height="{SIZE}" role="img">
  <defs>
    <radialGradient id="bg" cx="50%" cy="38%" r="80%">
      <stop offset="0%" stop-color="{bg_a}"/>
      <stop offset="100%" stop-color="{bg_b}"/>
    </radialGradient>
  </defs>
  <rect width="{SIZE}" height="{SIZE}" fill="url(#bg)"/>
  {_stitch_pattern(dark)}
  <circle cx="300" cy="300" r="188" fill="#ffffff" opacity="0.45"/>
  {icon}
</svg>
'''


def _variant(svg, variant):
    """Slightly shift background hues for gallery variants."""
    import re

    def shift(m):
        r, g, b = int(m[1][0:2], 16), int(m[1][2:4], 16), int(m[1][4:6], 16)
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        h = (h + (0.045 if variant == "a" else -0.045)) % 1.0
        r2, g2, b2 = [int(c * 255) for c in colorsys.hls_to_rgb(h, l, s)]
        return f'#{r2:02x}{g2:02x}{b2:02x}'

    return re.sub(r'#([0-9a-f]{6})(?=")', shift, svg, count=0)


def _save_svg(path, svg):
    """Save via Django storage API — works with local /media AND Cloudinary."""
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage

    if default_storage.exists(path):
        return False
    default_storage.save(path, ContentFile(svg.encode("utf-8")))
    return True


def ensure_demo_images(verbose=True):
    """Generate SVG images for every product missing one, plus gallery images."""
    from store.models import Product, ProductImage

    made = 0
    for p in Product.objects.select_related("category"):
        cat = p.category.name if p.category else "Home Decor"
        if not p.main_image:
            fname = f"products/{p.slug}.svg"
            _save_svg(fname, generate_svg(p.slug, cat))
            p.main_image.name = fname
            p.save(update_fields=["main_image"])
            made += 1
        if p.main_image and not p.images.exists():
            for suffix in ("a", "b"):
                gname = f"products/gallery/{p.slug}-{suffix}.svg"
                _save_svg(gname, _variant(generate_svg(p.slug, cat), suffix))
                ProductImage.objects.create(product=p, image=gname)
                made += 1
    if verbose:
        print(f"Demo product images generated: {made}")
    return made


def ensure_category_images(verbose=True):
    """Generate demo art for every category without an image."""
    from store.models import Category

    made = 0
    for cat in Category.objects.all():
        if cat.image:
            continue
        slug = cat.slug or cat.name.lower().replace(" ", "-")
        fname = f"categories/{slug}.svg"
        _save_svg(fname, generate_svg(slug, cat.name))
        cat.image.name = fname
        cat.save(update_fields=["image"])
        made += 1
    if verbose:
        print(f"Demo category images generated: {made}")
    return made


def ensure_blog_covers(verbose=True):
    """Generate demo cover art for every blog post without a cover."""
    from blog.models import BlogPost

    made = 0
    for post in BlogPost.objects.all():
        if post.cover_image:
            continue
        fname = f"blog/{post.slug}.svg"
        _save_svg(fname, generate_svg(post.slug, post.title))
        post.cover_image.name = fname
        post.save(update_fields=["cover_image"])
        made += 1
    if verbose:
        print(f"Demo blog covers generated: {made}")
    return made


if __name__ == "__main__":
    ensure_demo_images()
    ensure_category_images()
    ensure_blog_covers()
