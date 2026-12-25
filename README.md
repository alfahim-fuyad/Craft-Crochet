# Crochet with Ema — Handmade E-commerce Website

A complete Django e-commerce platform for handmade crochet goods, following a clean,
modular, low-RAM, storage-efficient architecture. Built for **Crochet with Ema** in Bangladesh.

## Store Info

- **Name:** Crochet with Ema
- **Tagline:** Handmade Goods, Made with Love
- **Phone:** +880 1338136424
- **Email:** md.alfahim.fuyad@gmail.com
- **Facebook:** https://www.facebook.com/profile.php?id=61586488530262

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) Connect Neon Postgres + Cloudinary — copy .env.example to .env
#    DATABASE_URL=postgresql://user:pass@ep-...-pooler...neon.tech/neondb?sslmode=require
#    CLOUDINARY_URL=cloudinary://<api_key>:<api_secret>@<cloud_name>
#    Leave both unset → local SQLite + /media storage (great for development)
python manage.py migrate

# 3. Seed demo data (creates superuser + categories + products + blog)
python manage.py shell < scripts/seed_data.py
# or: PYTHONPATH=. python scripts/seed_data.py

# 4. Create the admin superuser from .env (DJANGO_SUPERUSER_* variables)
python manage.py ensure_superuser

# 5. Run the server
python manage.py runserver
```

Visit `http://localhost:8000/`.

**Django admin login (from `.env`):** `fuad` / `Fuad556805@@` — admin/
`/admin/` and the staff dashboard. The credentials live in the
`DJANGO_SUPERUSER_USERNAME` / `DJANGO_SUPERUSER_EMAIL` /
`DJANGO_SUPERUSER_PASSWORD` variables; change them in `.env` and run
`python manage.py ensure_superuser --reset-password` to apply.

## Project Structure

```
crochet_with_ema/
├── manage.py
├── requirements.txt
├── Procfile / runtime.txt / .env.example
├── craft_crochet/              # Django project package
│   ├── settings.py             # env-driven config, low-RAM tuning
│   ├── urls.py                 # root URL routing + custom 404/500
│   ├── wsgi.py / asgi.py
├── apps/
│   ├── core/                   # home, about, contact, FAQ, privacy, terms
│   ├── store/                  # products, cart, checkout, orders, reviews, coupons
│   ├── accounts/               # auth, profile, addresses, wishlist, OTP password reset
│   ├── blog/                   # blog posts, categories, comments
│   └── dashboard/              # admin analytics, sales reports, order management
├── templates/
│   ├── base.html               # shared layout
│   ├── includes/               # navbar, footer, product_card partials
│   ├── core/ store/ accounts/ blog/ dashboard/
├── static/
│   ├── css/
│   │   ├── main.css            # entry point (imports modules)
│   │   ├── base/               # variables, reset, typography, global
│   │   ├── core.css            # hero, sections, testimonials
│   │   ├── store.css           # product cards, cart, checkout
│   │   └── extras.css          # accounts, blog, dashboard
│   ├── js/main.js              # theme toggle, search, gallery, qty selector
│   └── images/                 # SVG placeholders + hero art
├── media/                      # user uploads (gitignored)
└── scripts/
    ├── seed_data.py            # demo data seeding
    └── test_functional.py      # end-to-end functional test
```

## Architecture Decisions

- **Modular apps** — each app owns its models, views, urls, admin, forms.
- **Shared templates** — base.html + includes/ for navbar/footer/product_card (DRY).
- **Modular CSS** — `@import` chain in main.css; base tokens first, then per-app.
- **Glassmorphism navbar** with backdrop-filter blur (DermaCheckerBD theme pattern).
- **Handmade green craft palette** — deep forest green primary, mint accents, cream backgrounds.
- **Dark mode** — CSS variables + localStorage toggle, synced with Bootstrap 5.3 `data-bs-theme`.
- **Floating chat widget** — rule-based assistant with quick replies, clear button and
  session-persisted conversation; deep-links to Facebook Messenger & WhatsApp.
- **Rotating announcement bar** — pipe-separated messages in SiteSettings rotate automatically.
- **Database & images** — Neon PostgreSQL via `DATABASE_URL`, Cloudinary media via
  `CLOUDINARY_URL` (both env-driven; SQLite + local `/media` fallback in dev).

## Performance & Low-RAM Optimizations

- **`select_related` / `prefetch_related`** everywhere to prevent N+1 queries.
- **Database indexes** on hot filter columns (slug, is_active, category, price, status).
- **Pagination** on product list (12/page), blog (6/page), dashboard tables (20/page).
- **Lazy loading** on product images (`loading="lazy"`).
- **Local-memory cache** (`LocMemCache`) with MAX_ENTRIES cap — no Redis dependency.
- **DB-backed sessions** with 7-day expiry — no in-memory session store.
- **Minimal middleware** — only Django's built-in + WhiteNoise.
- **No background processes** — no Celery, no watchdogs, no model warmup daemons.
- **Disabling unused loggers** — NullHandler root, no file I/O.
- **`FILE_UPLOAD_MAX_MEMORY_SIZE`** = 5 MB — small files stay in memory, big ones stream to disk.
- **WhiteNoise** with `CompressedManifestStaticFilesStorage` in prod — gzip + cache-busting.
- **WebP image variants** — `python manage.py generate_webp` (runs in `build.sh` and the
  Procfile release step) writes width-specific WebP siblings for every local media image
  (e.g. `rose.600w.webp` next to `rose.jpg`); the `smart_img` filter serves the closest
  variant at or below the display width, so a 1.7 MB photo ships as a ~20-80 KB WebP.
  With Cloudinary storage, `f_auto/q_auto` transformations do the same job remotely.
- **Hero images** use `<picture>` with WebP sources (JPEG fallback preserved).
- **CDN integration** — set `CDN_URL=https://cdn.your-domain.com` (pull-zone CDN in front
  of the site) and every `{% static %}` + `/media/` URL is served from the CDN edge
  automatically, plus a `preconnect` hint in `<head>`. Leave unset = no behavior change.
- **Production media serving with cache headers** — without Cloudinary, `/media/` is
  served with `Cache-Control: max-age=7d` + conditional GET (was a 404 in production mode).
- **Cached read paths** — home sections, shop categories, product-detail rating
  aggregates (keyed by denormalized rating fields → instant invalidation) and dashboard
  badges skip their queries on warm requests.
- **Gunicorn `--preload` + 2 workers × 2 threads + max-requests recycling** (Procfile and
  start.sh) — shared copy-on-write memory, bounded worker lifetime. Set `WEB_CONCURRENCY=1`
  on very small free tiers.
- **`WHITENOISE_KEEP_ONLY_FILES`** in production — only manifest-listed hashed files are
  served, keeping the static index minimal (verified: no un-hashed static references exist).

## Features Implemented

### Storefront
- Home: hero, popular categories, featured/new arrivals/best sellers/trending, testimonials, newsletter, special offer banner
- Shop: search, filter (category/price/availability/badges), sort (newest/price/popularity/rating), pagination
- Product detail: gallery + thumbnails, variations, quantity selector, add-to-cart, wishlist, related products, reviews + rating
- Cart: add/update/remove, coupon apply, free-shipping progress bar, order summary
- Checkout: guest + user checkout, billing/shipping form, payment method selection (COD/bKash/Nagad)
- Order: confirmation page with payment instructions, order history, order detail with status

### Accounts
- Sign up / login / logout
- Profile view + edit (avatar, phone, bio, DOB)
- Change password
- Address book (add/edit/delete/set default)
- Wishlist (add/remove/move to cart)
- OTP-based password reset (in-memory OTP for dev, ready for email integration)

### Blog
- Post list with category filter + tutorial filter + pagination
- Post detail with comments, social share, related articles
- Add comment (authed users)

### Dashboard (staff-only)
- Dedicated admin panel at `/dashboard/` with its own modern shell (dark-green
  sidebar, topbar, responsive down to phones) — the storefront theme untouched
- Overview: KPI cards, 30-day revenue chart (Chart.js), order-status doughnut,
  top products, low-stock alerts, recent orders
- Analytics & Reports: selectable 7/30/90/365-day range, revenue & order
  trends, status/payment breakdowns, top products by revenue, sales by
  category, coupon usage, avg. order value, CSV export
- Orders: search + status filter, quick status dropdown per row, order detail
  with status & payment-status management
- Products: full add/edit/delete, gallery image upload & delete, size/color
  variations, activate/deactivate, SKU-safe delete guard (order-referenced
  products are protected)
- Categories: add / edit / delete with image; delete is blocked while a
  category still has products
- Inventory: stock levels, low-stock/out-of-stock filters, inventory value,
  inline stock adjustment
- Customers: registered accounts (orders/spent/reviews/wishlist) + guest
  checkouts, full customer profile page
- Coupons: full add / edit / delete / enable-disable with usage stats
- Reviews: approve / hide / delete moderation with automatic rating recompute
- Blog: post add / edit / delete, blog categories, comment moderation
- Content: home banners, homepage showcases, testimonials — full CRUD with
  live/hidden toggles; contact message inbox (read/unread/delete); newsletter
  subscribers (toggle/delete/CSV export)
- Site Settings: store identity, contact info, socials, shipping rules,
  announcement bar — editable from the dashboard, live immediately

### Security
- CSRF protection on all forms
- Password validation (min 8 chars, not common/numeric)
- `@login_required` on user-only views, `@staff_member_required` on dashboard
- `@require_POST` on destructive actions
- `transaction.atomic()` on order placement
- F-expression stock decrement (race-safe)
- Production: HSTS, secure cookies, SSL redirect, XSS filter, content-type nosniff

## Payment Methods

- **Cash on Delivery** — default, no integration needed
- **bKash / Nagad** — manual flow with payment instructions shown on confirmation
- **SSLCommerz** — payment method choice wired up; integration point marked in `store/models.py`

## Deployment

### Render / Heroku
1. Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`.
2. **Database — Neon:** create a project at neon.tech, copy the *pooled* connection string
   and set `DATABASE_URL=postgresql://user:pass@ep-...-pooler...neon.tech/neondb?sslmode=require`.
   `psycopg` is already in requirements.txt; TLS is on by default (`PG_SSLMODE` to override).
3. **Images — Cloudinary:** from the Cloudinary dashboard copy the `CLOUDINARY_URL`
   (`cloudinary://<key>:<secret>@<cloud_name>`). All product/category/blog/review images
   upload to Cloudinary automatically — no code changes needed. Seed demo art works there too
   (it saves through Django's storage API).
4. Add a `release` hook (already in Procfile) for migrate + collectstatic.
5. Set `PYTHON_VERSION` to 3.12.16 (see runtime.txt).

### First deploy on Neon + Cloudinary
```bash
python manage.py migrate
PYTHONPATH=. python scripts/seed_data.py   # demo data; images go to Cloudinary if configured
```

### Local production-mode test
```bash
DJANGO_DEBUG=False DJANGO_SECRET_KEY=test-key python manage.py collectstatic --no-input
gunicorn craft_crochet.wsgi:application
```

## Demo Data

Run `python scripts/seed_data.py` (after migrations) to create:
- 1 superuser from `.env` (`DJANGO_SUPERUSER_USERNAME`, default fallback `admin` / `admin12345`)
- 6 categories + 6 category showcases
- 19 products with prices, discounts, badges, ratings, variations
- 3 coupons (CRAFT15, WELCOME10, FESTIVE20)
- 4 testimonials
- 4 blog posts across 4 categories
- 3 newsletter subscribers
- 2 contact messages
- Site settings (singleton)

## License

Built for Crochet with Ema. All rights reserved.
