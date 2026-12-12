"""Seed demo data for Craft and Crochet — categories, products, blog posts, etc."""
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "craft_crochet.settings")
django.setup()

from django.contrib.auth import get_user_model
from store.models import Category, Product, ProductImage, ProductVariation, Coupon, Review
from core.models import Banner, CategoryShowcase, Testimonial, SiteSettings, ContactMessage, NewsletterSubscriber
from blog.models import BlogCategory, BlogPost
from accounts.models import Profile, Address

User = get_user_model()


def create_superuser():
    # Admin account comes from .env (DJANGO_SUPERUSER_*); falls back to the
    # demo credentials when the variables are not set.
    username = (os.environ.get("DJANGO_SUPERUSER_USERNAME") or "admin").strip()
    email = (os.environ.get("DJANGO_SUPERUSER_EMAIL") or "md.alfahim.fuyad@gmail.com").strip()
    password = os.environ.get("DJANGO_SUPERUSER_PASSWORD") or "admin12345"
    if not User.objects.filter(username=username).exists():
        u = User.objects.create_superuser(
            username=username, email=email,
            password=password, first_name=username.capitalize(),
        )
        Profile.objects.create(user=u, phone="+8801338136424")
        u.is_staff = True
        u.save()
        print(f"Superuser created: {username} / {password}")
    else:
        print(f"Superuser already exists: {username}")


def create_settings():
    SiteSettings.objects.update_or_create(pk=1, defaults={
        "store_name": "Craft and Crochet",
        "tagline": "Handmade Goods, Made with Love",
        "phone": "+880 1338136424",
        "email": "md.alfahim.fuyad@gmail.com",
        "address": "Dhaka, Bangladesh",
        "facebook_url": "https://www.facebook.com/profile.php?id=61586488530262",
        # Pipe-separated messages rotate in the announcement bar
        "announcement_text": " | ".join([
            "Free Shipping on Orders Over ৳1000!",
            "Handmade Goods, Made with Love",
            "Cash on Delivery Available All Over Bangladesh",
            "New Handmade Arrivals Every Week",
            "Use code CRAFT15 for 15% OFF",
        ]),
    })
    print("Site settings created.")


def create_categories():
    cats_data = [
        ("Crochet Flowers", "Handmade crochet flower bouquets and single blooms"),
        ("Crochet Bags", "Stylish handmade tote, market, and shoulder bags"),
        ("Home Decor", "Crochet wall hangings, coasters, table runners and more"),
        ("Crochet Toys", "Adorable amigurumi stuffed toys for all ages"),
        ("Crochet Clothing", "Handmade scarves, hats, headbands and accessories"),
        ("Crochet Earrings", "Lightweight crochet earrings in beautiful colors"),
    ]
    created = []
    for name, desc in cats_data:
        cat, _ = Category.objects.get_or_create(name=name, defaults={"description": desc})
        created.append(cat)
    for cat in created:
        CategoryShowcase.objects.get_or_create(name=cat.name, defaults={"order": created.index(cat)})
    print(f"Created {len(created)} categories.")
    return created


def create_products(categories):
    cat_flowers, cat_bags, cat_decor, cat_toys, cat_clothing, cat_earrings = categories
    products_data = [
        ("Pink Rose Crochet Bouquet", cat_flowers, 850, 700, 20, True, True, False, True,
         "A stunning bouquet of 7 handmade pink crochet roses, perfect for gifting or home decoration.",
         "Each rose is crafted with premium acrylic yarn and wrapped with green floral tape stems."),
        ("Cream Peony Crochet Bouquet", cat_flowers, 900, None, 15, True, False, False, True,
         "Elegant cream peonies handcrafted with love.",
         "A timeless bouquet that never wilts. 5 large peonies with leafy stems."),
        ("Sunflower Crochet Bouquet", cat_flowers, 750, 600, 25, False, True, True, False,
         "Bright and cheerful sunflowers to brighten any room.",
         "Set of 5 yellow sunflowers with brown centers and green stems."),
        ("Lavender Crochet Flowers", cat_flowers, 550, None, 30, False, False, False, False,
         "Relaxing lavender crochet stems for decor.",
         "Bundle of 10 lavender stems, perfect for vases or crafts."),
        ("Boho Market Tote Bag", cat_bags, 1200, None, 12, True, True, True, False,
         "Spacious handmade market bag with sturdy handles.",
         "Perfect for groceries, beach trips, or everyday use. Stretchy mesh design."),
        ("Crochet Shoulder Bag", cat_bags, 950, 800, 18, False, False, False, True,
         "Stylish everyday shoulder bag with button closure.",
         "Compact yet roomy. Comes with an adjustable strap."),
        ("Mini Crossbody Pouch", cat_bags, 650, None, 22, False, True, False, False,
         "Cute mini pouch for essentials.",
         "Perfect for phone, cards, and keys. Includes a long strap."),
        ("Crochet Wall Hanging", cat_decor, 1400, None, 8, True, False, False, True,
         "Beautiful boho wall hanging for your home.",
         "Macrame-style crochet with wooden dowel. Measures 60cm x 40cm."),
        ("Set of 6 Crochet Coasters", cat_decor, 480, 380, 40, False, True, True, False,
         "Colorful coaster set to protect your tables.",
         "Set of 6 in assorted colors. Absorbent and machine washable."),
        ("Crochet Table Runner", cat_decor, 1100, None, 10, False, False, False, False,
         "Elegant table runner for special occasions.",
         "Lace-pattern runner, 180cm long. Available in cream and pink."),
        ("Amigurumi Bunny Toy", cat_toys, 680, None, 16, True, True, False, True,
         "Adorable soft bunny toy for kids and adults.",
         "Safe for all ages. Stuffed with hypoallergenic fill. 20cm tall."),
        ("Crochet Bear Plush", cat_toys, 750, 600, 14, False, False, True, False,
         "Cuddly teddy bear handmade with love.",
         "Perfect gift for babies and kids. 25cm tall, washable."),
        ("Mini Owl Amigurumi", cat_toys, 420, None, 28, False, True, False, False,
         "Tiny owl keychain or decoration.",
         "Comes with a keyring. About 8cm tall. Multiple colors available."),
        ("Crochet Winter Scarf", cat_clothing, 980, None, 15, True, False, False, True,
         "Cozy warm scarf for winter.",
         "Soft acrylic yarn, 150cm long. Multiple colors available."),
        ("Crochet Beanie Hat", cat_clothing, 580, 480, 20, False, True, True, False,
         "Stylish warm beanie for everyone.",
         "One size fits most. Stretchy and comfortable."),
        ("Crochet Headband", cat_clothing, 350, None, 35, False, True, False, False,
         "Pretty headband with flower accent.",
         "Keeps ears warm in style. Stretchy band fits all."),
        ("Pink Crochet Flower Earrings", cat_earrings, 280, 220, 50, True, True, True, True,
         "Lightweight handmade earrings.",
         "Hypoallergenic hooks. Each pair is unique."),
        ("Cream Daisy Earrings", cat_earrings, 260, None, 45, False, False, False, False,
         "Sweet daisy earrings for everyday wear.",
         "Lightweight and comfortable. Nickel-free hooks."),
        ("Rainbow Crochet Earrings Set", cat_earrings, 450, None, 30, False, True, False, True,
         "Set of 3 colorful pairs.",
         "Mix and match! Comes in a gift box."),
    ]
    for idx, (name, cat, price, disc, stock, feat, best, new, trend, short, desc) in enumerate(products_data):
        obj, created = Product.objects.get_or_create(
            name=name,
            defaults={
                "category": cat, "price": price, "discount_price": disc, "stock": stock,
                "is_featured": feat, "is_best_seller": best, "is_new_arrival": new, "is_trending": trend,
                "short_description": short, "description": desc,
                "sold_count": best * 45 + trend * 30 + idx * 3,
                "rating_avg": 4 + (idx % 2) * 0.5,
                "rating_count": best * 12 + idx * 2,
                "tags": f"handmade, crochet, {cat.name.lower()}",
                "sku": f"CC-SEED-{idx+1:02d}",
            },
        )
        if not created:
            obj.category = cat
            obj.price = price
            obj.discount_price = disc
            obj.stock = stock
            obj.is_featured = feat
            obj.is_best_seller = best
            obj.is_new_arrival = new
            obj.is_trending = trend
            obj.short_description = short
            obj.description = desc
            obj.sold_count = best * 45 + trend * 30 + idx * 3
            obj.rating_avg = 4 + (idx % 2) * 0.5
            obj.rating_count = best * 12 + idx * 2
            obj.tags = f"handmade, crochet, {cat.name.lower()}"
            obj.save()
    print(f"Created {len(products_data)} products.")


def create_variations():
    p = Product.objects.filter(name="Pink Rose Crochet Bouquet").first()
    if p:
        ProductVariation.objects.get_or_create(product=p, name="Size", value="Small (5 roses)", defaults={"price_adjustment": 0, "stock": 10})
        ProductVariation.objects.get_or_create(product=p, name="Size", value="Medium (7 roses)", defaults={"price_adjustment": 150, "stock": 8})
        ProductVariation.objects.get_or_create(product=p, name="Size", value="Large (12 roses)", defaults={"price_adjustment": 400, "stock": 5})
    p2 = Product.objects.filter(name="Crochet Beanie Hat").first()
    if p2:
        ProductVariation.objects.get_or_create(product=p2, name="Color", value="Pink", defaults={"stock": 6})
        ProductVariation.objects.get_or_create(product=p2, name="Color", value="Cream", defaults={"stock": 7})
        ProductVariation.objects.get_or_create(product=p2, name="Color", value="Grey", defaults={"stock": 7})
    print("Created variations.")


def create_coupons():
    coupons = [("CRAFT15", 15, 500, 1000), ("WELCOME10", 10, 0, 500), ("FESTIVE20", 20, 1000, 200)]
    for code, pct, min_o, max_u in coupons:
        Coupon.objects.update_or_create(code=code, defaults={
            "discount_percent": pct, "min_order": min_o, "max_uses": max_u,
            "used_count": 0, "is_active": True,
        })
    print(f"Created {len(coupons)} coupons.")


def create_testimonials():
    testimonials = [
        ("Sumaiya Rahman", "Dhaka", 5, "The crochet bouquet is absolutely stunning! Looks even better in person. Fast delivery too."),
        ("Ariful Islam", "Chittagong", 5, "Bought the market tote bag — super sturdy and beautiful. Will buy more as gifts!"),
        ("Nusrat Jahan", "Sylhet", 5, "The amigurumi bunny was a hit at my daughter's birthday. Quality is amazing."),
        ("Tanvir Ahmed", "Dhaka", 4, "Lovely handmade products. The earrings are lightweight and pretty. Recommended!"),
    ]
    for name, loc, rating, msg in testimonials:
        Testimonial.objects.get_or_create(name=name, defaults={"location": loc, "rating": rating, "message": msg})
    print(f"Created {len(testimonials)} testimonials.")


def create_blog():
    cat_tutorial, _ = BlogCategory.objects.get_or_create(name="Tutorials")
    cat_ideas, _ = BlogCategory.objects.get_or_create(name="Craft Ideas")
    cat_tips, _ = BlogCategory.objects.get_or_create(name="Tips & Tricks")
    cat_diy, _ = BlogCategory.objects.get_or_create(name="DIY Projects")
    admin = User.objects.filter(is_superuser=True).first()
    posts = [
        ("How to Crochet Your First Rose — Step by Step Tutorial", cat_tutorial, True,
         "Learn to make a beautiful crochet rose from scratch.",
         "Crocheting your first flower is a magical moment. In this tutorial, I'll walk you through creating a simple but stunning crochet rose.\n\nMaterials needed:\n- Medium weight yarn (pink and green)\n- 4mm crochet hook\n- Scissors\n- Tapestry needle\n\nStep 1: Start with a magic ring\nThe magic ring is the foundation of most amigurumi and flower patterns.\n\nStep 2: Chain 3\nThis counts as your first double crochet.\n\nStep 3: Work 11 double crochets into the ring\nPull the ring tight to close.\n\nStep 4: Create the petals\nFor each petal, chain 3, then work 3 double crochets into the next stitch.\n\nStep 5: Add a stem\nUse green yarn to create a chain as long as you want your stem.\n\nStep 6: Assemble\nSew the flower to the stem. Your first crochet rose is complete!\n\nPractice makes perfect. Happy crocheting!"),
        ("5 Easy Crochet Gift Ideas for Any Occasion", cat_ideas, False,
         "Stuck on gift ideas? These crochet projects make perfect presents.",
         "Looking for the perfect handmade gift? Here are 5 crochet ideas that anyone would love.\n\n1. Crochet Flower Bouquet — lasts forever, perfect for any occasion.\n\n2. Cozy Scarf — a timeless gift in the recipient's favorite color.\n\n3. Amigurumi Toy — cute stuffed animals are always a hit.\n\n4. Coaster Set — practical and pretty housewarming gift.\n\n5. Market Bag — eco-friendly and beautiful.\n\nThe best part about handmade gifts? Each stitch carries love. Start your next gift project today!"),
        ("Beginner's Guide: Choosing the Right Yarn", cat_tips, False,
         "Not sure which yarn to use? This guide will help you choose.",
         "Choosing the right yarn can make or break your crochet project.\n\nYarn Weights:\n- Lace (0): Delicate shawls\n- Worsted (4): Most common — scarves, hats, bags\n- Bulky (5): Quick blankets\n\nYarn Fibers:\n- Acrylic: Affordable, great for beginners\n- Cotton: Breathable, great for coasters\n- Wool: Warm, perfect for winter\n\nFor your first projects, I recommend worsted weight acrylic yarn. Always buy enough yarn from the same dye lot!"),
        ("DIY Crochet Plant Hanger — Bring Plants Indoors", cat_diy, True,
         "Make a beautiful crochet plant hanger for your indoor jungle.",
         "Crochet plant hangers add a bohemian touch to any room.\n\nYou'll need:\n- Cotton cord or jute yarn\n- 6mm crochet hook\n- A pot to measure\n- Wooden ring for hanging\n\nPattern:\n1. Start with a slip knot on the ring\n2. Chain 40\n3. Create the pot holder\n4. Work in rounds to fit your pot\n5. Create 4 strands to cradle the pot\n6. Braid back up to the ring\n7. Secure and hang!\n\nThis project takes about 2 hours for beginners. Use cotton yarn for durability."),
    ]
    for title, cat, is_tut, excerpt, body in posts:
        BlogPost.objects.update_or_create(title=title, defaults={
            "category": cat, "author": admin, "excerpt": excerpt, "body": body,
            "status": "published", "is_tutorial": is_tut,
        })
    print(f"Created {len(posts)} blog posts.")


def create_newsletter():
    emails = ["craft_lover@gmail.com", "handmade_fan@yahoo.com", "crochet_king@outlook.com"]
    for e in emails:
        NewsletterSubscriber.objects.get_or_create(email=e)
    print(f"Created {len(emails)} newsletter subscribers.")


def create_contact_messages():
    msgs = [
        ("Rina Akter", "rina@example.com", "Custom Order Inquiry", "Hi, I'd like to order a custom crochet bouquet for a wedding. Can you make 20 white roses?"),
        ("Karim Uddin", "karim@example.com", "Bulk Order", "Hello, we run a gift shop and want to stock your products. Do you offer wholesale pricing?"),
    ]
    for name, email, subject, message in msgs:
        ContactMessage.objects.get_or_create(name=name, defaults={"email": email, "subject": subject, "message": message})
    print(f"Created {len(msgs)} contact messages.")


if __name__ == "__main__":
    create_superuser()
    create_settings()
    categories = create_categories()
    create_products(categories)
    create_variations()
    create_coupons()
    create_testimonials()
    create_blog()
    create_newsletter()
    create_contact_messages()
    # Demo artwork (SVG) for products, categories and blog covers — saved via
    # Django's storage API, so it lands in /media locally or Cloudinary in prod
    from scripts.demo_svg import ensure_blog_covers, ensure_category_images, ensure_demo_images
    ensure_demo_images()
    ensure_category_images()
    ensure_blog_covers()
    print("\n=== Seed complete ===")
    _u = (os.environ.get("DJANGO_SUPERUSER_USERNAME") or "admin").strip()
    _p = os.environ.get("DJANGO_SUPERUSER_PASSWORD") or "admin12345"
    print(f"Login: {_u} / {_p}")
