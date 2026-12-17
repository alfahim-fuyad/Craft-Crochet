"""Create 3 demo products with images so the storefront is never empty.

Run: python manage.py seed_demo_products
Safe to run repeatedly — existing products are skipped (idempotent).
Works with BOTH storage backends: local /media and Cloudinary, because the
image goes through Django's default storage API.

Seeded automatically in the release step (see Procfile); remove it there if
you only ever want it on demand.
"""
from decimal import Decimal
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand

from store.models import Category, Product

PROJECT_ROOT = Path(__file__).resolve().parents[3]

CATEGORIES = [
    ("Crochet Bouquets", "Handmade crochet flower bouquets that never wilt — perfect gifts."),
    ("Home & Kitchen", "Cozy crochet decor and kitchen essentials, made with love."),
    ("Baby & Kids", "Soft, safe and adorable crochet pieces for little ones."),
]

PRODUCTS = [
    {
        "name": "Handmade Red Rose Crochet Bouquet",
        "category": "Crochet Bouquets",
        "price": Decimal("850"), "discount_price": Decimal("749"),
        "stock": 12,
        "short_description": "Forever roses — a wrapped crochet bouquet that never wilts.",
        "description": "A stunning bouquet of red crochet carnations wrapped in white "
                       "paper with a satin ribbon. Handmade stitch by stitch by our "
                       "artisans; it never wilts and needs no water. Perfect for "
                       "birthdays, anniversaries and Valentine's gifting.",
        "image": "static/images/gifts-from-the-heart.jpg",
        "tags": "bouquet,gift,roses,valentine",
        "is_featured": True, "is_best_seller": True, "is_trending": True,
    },
    {
        "name": "Crochet Coaster Set with Rose Design",
        "category": "Home & Kitchen",
        "price": Decimal("350"),
        "stock": 20,
        "short_description": "Set of 4 heatproof crochet coasters with rose clusters.",
        "description": "Protect your tables in style — a set of four thick crochet "
                       "coasters with a red rose cluster stitch, woven over ceramic "
                       "for shape. Washable and heatproof for cups, mugs and teapots.",
        "image": "static/images/new_trasures.jpg",
        "tags": "coaster,home,kitchen,rose",
        "is_new_arrival": True, "is_featured": True,
    },
    {
        "name": "Crochet Baby Shoes with White Strap",
        "category": "Baby & Kids",
        "price": Decimal("550"),
        "stock": 15,
        "short_description": "Soft cotton booties for 0-12 months — gentle on tiny feet.",
        "description": "Adorable handmade crochet baby shoes with an adjustable white "
                       "strap, crocheted in soft baby-cotton yarn. Breathable, machine "
                       "washable (gentle cycle) and safe for delicate newborn skin. "
                       "Fits 0-12 months.",
        "image": "static/images/shoe.jpg",
        "tags": "baby,shoes,booties,newborn",
        "is_new_arrival": True, "is_trending": True,
    },
]


class Command(BaseCommand):
    help = "Create 3 demo products (with images) for the storefront. Idempotent."

    def handle(self, *args, **options):
        created = skipped = 0

        for name, description in CATEGORIES:
            cat, was_created = Category.objects.get_or_create(
                name=name, defaults={"description": description, "is_active": True}
            )
            if was_created:
                self.stdout.write(self.style.SUCCESS(f"  + category: {name}"))

        for spec in PRODUCTS:
            existing = Product.objects.filter(name=spec["name"]).first()
            if existing:
                skipped += 1
                self.stdout.write(f"  = product exists: {spec['name']}")
                continue

            cat = Category.objects.get(name=spec["category"])
            product = Product.objects.create(
                name=spec["name"],
                category=cat,
                short_description=spec["short_description"],
                description=spec["description"],
                price=spec["price"],
                discount_price=spec.get("discount_price"),
                stock=spec["stock"],
                tags=spec["tags"],
                is_active=True,
                is_featured=spec.get("is_featured", False),
                is_best_seller=spec.get("is_best_seller", False),
                is_new_arrival=spec.get("is_new_arrival", False),
                is_trending=spec.get("is_trending", False),
            )

            src = PROJECT_ROOT / spec["image"]
            with open(src, "rb") as fh:
                product.main_image.save(Path(src).name, File(fh), save=True)

            created += 1
            self.stdout.write(self.style.SUCCESS(
                f"  + product: {product.name} "
                f"(৳{product.effective_price}, slug={product.slug}, "
                f"image={product.main_image.name})"
            ))

        total = Product.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f"Done: {created} created, {skipped} skipped, {total} product(s) total."
        ))
