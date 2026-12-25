# Crochet with Ema — Performance Optimization (স্লো সাইট ফিক্স)

**তারিখ:** ২০২৬-১২-১৭ · **স্কোপ:** সাইট স্লো হওয়া + RAM ব্যবহার কমানো

সাইট স্লো লাগার ৩টা আলাদা কারণ ছিল — সার্ভার সাইড কুয়েরি বর্জন, ফ্রন্টএন্ড লোডিং, আর RAM নষ্ট। নিচে কী কী ঠিক করা হয়েছে সব তালিকা করা হলো।

---

## ১. ফ্রন্টএন্ড — পেজ দেখা দিতে যে দেরি হতো (সবচেয়ে বড় কারণ)

| সমস্যা | আগে | এখন |
|---|---|---|
| CSS `@import` চেইন | ব্রাউজার **৭টা ফাইল সিরিয়ালি** ডাউনলোড করত (`main.css` → ৭টা @import), ততক্ষণ কিছুই রেন্ডার হতো না | ৭টা ফাইল এক `main.css`-এ ইনলাইন — **১টা রিকোয়েস্ট** |
| Lucide icons JS | `unpkg.com/lucide@latest` — প্রতি ভিজিটে রিডাইরেক্ট, ক্যাশ নেই, স্লো CDN | `cdn.jsdelivr.net/npm/lucide@0.462.0` — pin করা ভার্সন, CDN এজ ক্যাশ (storefront + dashboard দুই জায়গায়) |
| হিরো ছবি | 1448px ফটো, ২৮৮–২৯৬ KB | 1000px + প্রগ্রেসিভ JPEG: **132 KB / 94 KB / 65 KB** (~৬০% কম) |
| Layout shift | হিরো ছবিতে width/height নেই — টেক্সট লাফাত | `width`/`height` অ্যাট্রিবিউট + `decoding="async"` |
| প্রোডাক্ট/ব্লগ ছবি | ফুল-সাইজ অরিজিনাল সার্ভ হতো | নতুন `smart_img` ফিল্টার — Cloudinary হলে `f_auto,q_auto,w_600` ট্রান্সফরমেশন বসে (2 MB ফটো ≈ 40–80 KB WebP হয়ে যায়); লোকাল মিডিয়া হলে URL অপরিবর্তিত |

## ২. সার্ভার — প্রতি পেজে অতিরিক্ত ডেটাবেস কুয়েরি (Neon-এ প্রতি কুয়েরি ~২০–৫০ms, এটাই ল্যাগ)

| জায়গা | আগে | এখন |
|---|---|---|
| `cart_context` (প্রতিটা পেজে চলে) | ৪–৫টা কুয়েরি, প্রতিটা CartItem রো মেমোরিতে লোড হয়ে Python-এ sum হতো | **১টা aggregate কুয়েরি** (count + total SQL-এই হিসাব), কোনো রো লোড হয় না |
| `SiteSettings` + navbar categories | প্রতি রিকোয়েস্টে ২টা কুয়েরি, ক্যাশ ছিল না | **৫ মিনিট ক্যাশ** — প্রায় সব রিকোয়েস্টে ০ কুয়েরি |
| `Cart.subtotal/item_count/discount` properties | টেমপ্লেট একই প্রপার্টি ৩–৪ বার ডাকলে **বারবার কুয়েরি** + সব রো মেমোরিতে | SQL aggregate + ইনস্ট্যান্স-মেমোইজেশন — cart পেজ **১৬ → ৮ কুয়েরি** |
| Review rating রি-ক্যালকুলেশন | সব রিভিউ রো লোড করে Python-এ গড় | `Avg()`/`Count()` aggregate — ১ কুয়েরি |

## ৩. RAM — মেমোরি নষ্ট করার জায়গা

| সমস্যা | ফিক্স |
|---|---|
| `category_detail`, `best_sellers`, `new_arrivals`, `my_orders` — **সব রো একসাথে** লোড হতো (১০০০ প্রোডাক্ট = ১০০০ অবজেক্ট RAM-এ) | চারটা ভিউতেই **pagination (১২/পেজ)** + টেমপ্লেটে pagination UI যোগ |
| gunicorn worker-রা আলাদাভাবে Django লোড করত → RAM ডুপ্লিকেট | Procfile-এ **`--preload`** (কপি-অন-রাইটে মেমোরি শেয়ার) + `--timeout 60` |
| Dashboard আপলোড: 2–5 MB ফোন ফটো হুবহু সেভ হতো | নতুন `store/image_utils.resize_upload` — আপলোড হওয়ার সময়ই 800px-এ রিসাইজ + EXIF রোটেশন ফিক্স; Cloudinary স্টোরেজ হলে স্কিপ (display-side transform আছে) |

## ৪. যা ইচ্ছাকৃতভাবে বদলানো হয়নি

- **Google Fonts-এর ওয়েট তালিকা** — CSS-এ Quicksand 500/700/800 আর Dancing Script 700 (ব্র্যান্ড লোগো) ব্যবহৃত; কমালে লোগো/হেডিংয়ের চেহারা বদলে যেত। ব্রাউজার যা রেন্ডার হয় তাই-ই ডাউনলোড করে, তাই এটা রাখাই ঠিক।
- ফ্রাগমেন্ট/ফুল-পেজ ক্যাশ — প্রোডাক্ট কার্ডে per-user wishlist বাটন ও `{% csrf_token %}` আছে; ক্যাশ করলে অন্য ইউজারের cart/CSRF ভেঙে যেত। বদলে query-level অপটিমাইজেশন করা হয়েছে।

## ৫. প্রোডাক্ট পোস্ট না হওয়ার ফিক্স (২য় ধাপ)

**স্টোরেজ প্ল্যান:** লেখা/ডেটা → **Neon Postgres** (`DATABASE_URL`), ছবি → **Cloudinary** (`CLOUDINARY_URL`)। দুটোই settings-এ ওয়্যার করা আছে।

| বাগ | কারণ | ফিক্স |
|---|---|---|
| CLOUDINARY_URL দিলে প্রোডাক্ট/সব আপলোড 500 | settings-এ `cloudinary.storage.CloudinaryMediaStorage` ব্যাকএন্ড ব্যবহার করা হয়েছিল — এই ক্লাস `cloudinary` প্যাকেজের **কোনো ভার্সনেই নেই** (টেস্ট করে প্রমাণিত: 1.44 ও 1.48 দুটোতেই ImportError) | `django-cloudinary-storage` প্যাকেজ (requirements যোগ হয়েছে) + backend `cloudinary_storage.storage.MediaCloudinaryStorage` + INSTALLED_APPS-এ `cloudinary_storage` |
| একই নামের প্রোডাক্ট দ্বিতীয়বার পোস্ট করলে 500 | slug unique কিন্তু slugify রেজাল্ট আগেরটার সাথে মিলে যেত → IntegrityError | নতুন `core/utils.unique_slug` — `-2`, `-3`… সাফিক্স; Product/Category/BlogCategory/BlogPost সব মডেলে বসানো |
| **বাংলা নামের প্রোডাক্ট পোস্টই হতো না** | `slugify()` ASCII না-হলে সব অক্ষর মুছে খালি slug বানাত → crash | ASCII slug → fallback unicode slug (বাংলা অক্ষর থাকে, URL-এ encode হয়) → তাও খালি হলে random slug |
| বড় আপলোড ছবি হুবহু সেভ হতো | resize শেষে একই নামে সেভ করলে storage random নতুন নাম দিত, মডেল পুরনো ফাইলে থেকে যেত | আগে পুরনো ফাইল delete, তারপর একই নামে রিসাইজড ফাইল লেখা হয় |

## ৬. ৩টা ডেমো প্রোডাক্ট

নতুন কমান্ড: `python manage.py seed_demo_products` — **release/build step-এ অটো চলে** (Procfile + build.sh), তাই পরের deploy-এই চলে আসবে:

1. **Handmade Red Rose Crochet Bouquet** — ৳850 → **৳749** (Crochet Bouquets, featured + best seller)
2. **Crochet Coaster Set with Rose Design** — **৳350** (Home & Kitchen, featured + new arrival)
3. **Crochet Baby Shoes with White Strap** — **৳550** (Baby & Kids, new arrival + trending)

প্রতিটার সাথে ছবি, stock, বর্ণনা — সব দেওয়া। কমান্ড idempotent: বারবার চালালেও ডুপ্লিকেট হবে না। চাইলে dashboard থেকে এডিট/ডিলিট করতে পারবেন।

## ৭. ভেরিফিকেশন

`python manage.py check` → 0 issue (SQLite ও CLOUDINARY_URL-সহ দুই মোডেই) · টেস্ট-ক্লায়েন্টে home/shop/category/product/cart/blog/dashboard/my-orders সব 200 · dashboard ফর্ম থেকে প্রোডাক্ট + ছবি পোস্ট 302 ✔ · ডুপ্লিকেট ও বাংলা নাম পোস্ট সফল ✔ · seed কমান্ড ২ বার চালানো = দ্বিতীয়বার সব skip ✔ · CLOUDINARY_URL সেট করলে default storage = MediaCloudinaryStorage ✔

## ৮. অ্যাডমিন ড্যাশবোর্ড পলিশ (৩য় ধাপ)

**ডিজাইন:** সফ্ট hover-lift কার্ড/KPI, সাইডবার অ্যাকটিভ আইটেমে অ্যাকসেন্ট বার, স্মুথ ট্রানজিশন (উইন্ডো প্যাজিনেশন বাটন, ফিল্টার পিল, বাটন, টেবিল রো), আইকনসহ পরিষ্কার empty state, সরু কাস্টম স্ক্রলবার, ফোকাস-ভিজিবল রিং, টোস্ট অ্যানিমেশন। Product/Orders/Inventory কার্ড হেডে কাউন্ট চিপ। মোবাইলে (375px) কোনো horizontal overflow নেই — টেবিল container-এর ভেতরে স্ক্রল করে।

**বাগ/সিকিউরিটি ফিক্স:**

| সমস্যা | ফিক্স |
|---|---|
| Gallery upload-এ সার্ভার-সাইড ভ্যালিডেশন ছিল না — rename করা .html/.exe ফাইল /media-তে জমা হয়ে stored XSS হতে পারত | `validate_image_upload()`: এক্সটেনশন + content-type + 10MB লিমিট + Pillow দিয়ে আসল decode; অবৈত ফাইল skip + মেসেজ |
| Orders CSV লিংকে `q` URL-encode হতো না — স্পেস/বাংলা সার্চে লিংক ভাঙত | ভিউ থেকে `export_query = request.GET.urlencode()` |
| এডিট পেজ থেকে toggle/delete করলে products লিস্টে ছেড়ে চলে যেত | `_back()` — শুধু /dashboard পাথ referer হলে সেখানেই ফেরে (off-site redirect-safe) |
| ImageField-এর ডিফল্ট "Currently: …jpg ☐ Clear" রেন্ডারিং জঘন্য | নতুন `CleanImageInput` উইজেট (কমপ্যাক্ট প্রিভিউ + Clear); product ফর্মে প্লেইন পিকার — প্রিভিউ কার্ড + Remove বাটনই যথেষ্ট |
| অবৈত order status POST নীরবে উপেক্ষিত হতো | এখন স্পষ্ট error মেসেজ |
| Messages inbox-এ ফিল্টার/বাল্ক অ্যাকশন নেই | All/Unread/Read পিল + "Mark all as read" |
| পেজিনেশনে শুধু Prev/Next | নম্বরযুক্ত পেজ + ellipsis window |
| Overview-তে ডেটা না থাকলে ফাঁকা doughnut কার্ড | খালি অবস্থায় মেসেজ দেখে; KPI-তে 30d ট্রেন্ড সাব-লাইন |

মৃত `_content_crud` হেল্পার মুছে ফেলা হয়েছে।

**ভেরিফিকেশন:** ২৫টা ড্যাশবোর্ড পেজ 200 · gallery-তে ভ্যালিড ছবি সেভ, html/fake রিজেক্ট ✔ · mark-all-read ✔ · এনকোডেড CSV export ✔ · referer redirect ✔ · numbered pagination ✔ · review approve-এ rating আপডেট ✔ · agent-browser দিয়ে overview/products/edit/banner/messages স্ক্রিনশট যাচাই + 375px মোবাইল ভিউ ✔

## ৯. স্টোরফ্রন্ট মোবাইল + স্মুথনেস + রিভিউ + টোস্ট (৪র্থ ধাপ)

**স্মুথ AJAX ফ্লো (পেজ রিলোড নেই):** Add to Cart আর Wishlist এখন fetch দিয়ে POST → নেভবারের cart badge/total আর wishlist badge লাইভ আপডেট হয়, স্ক্রিন ঝিলিক করে রিলোড হয় না। JS না চললে আগের মতো classic POST কাজ করে (fallback), স্টক ছাড়িয়ে গেলে JSON error।

**৩-সেকেন্ড টোস্ট:** নতুন `CC.toast()` — dark pill, টাইপ অনুযায়ী আইকন (cart/heart/success/error), bottom-center, ঠিক ৩ সেকেন্ডে fade-out। Django flash messages-ও এখন এই টোস্টেই আসে (আগের ৬-সেকেন্ড Bootstrap toast বদলে)। "X added to wishlist" / "Added to cart" — সব এভাবে দেখায়।

**Wishlist হার্ট:** প্রোডাক্ট কার্ডে AJAX টগল + wishlisted হলে লাল filled heart (context processor থেকে `wishlist_ids` — ১টা কোয়েরি)। প্রোডাক্ট পেজের বাটনেও একই অবস্থা + "In Your Wishlist" লেবেল। Wishlist পেজে remove → আইটেম fade-out।

**মোবাইল ফিক্স (মূল টার্গেট):**
- প্রোডাক্ট কার্ডের heart/quick-view বাটন আগে `:hover`-only ছিল — টাচ ডিভাইসে অদৃশ্য! এখন `@media (hover: none)`-এ সবসময় দৃশ্যমান।
- Product detail-এ nested `<form>` বৈধ HTML নয় — wishlist ফর্ম আলাদা করা হয়েছে (বাটন `form="id"` দিয়ে যুক্ত)।
- main.js-এ `?v=` ক্যাশ-বাস্টার (deploy-পরবর্তী পুরনো JS সমস্যা এড়াতে)।

**প্রফেশনাল রিভিউ সিস্টেম:** সামারি কার্ড (বড় গড় + স্টার + ৫→১ distribution bars — live aggregate থেকে, denormalized ফিল্ডের সাথে অসামঞ্জস্য নেই) · রিভিউ তালিকায় **Verified Buyer** ব্যাজ (রিভিউয়ারের এই প্রোডাক্টের delivered অর্ডার আছে কিনা — ১টা কোয়েরি) · ইন্টারঅ্যাকটিভ star picker (pure CSS, ডিফল্ট ৫★, hover effect) · টাইটল/বডি/অপশনাল ছবি · "already reviewed" অবস্থা · গেস্টের জন্য sign-in প্রম্পট (`?next=` সহ)। রিভিউয়ের ছবি এখন আপলোডের সময় resize হয় (আগে ৫MB ফোন-ফটো full-size সার্ভ হতো)।

**পারফ:** প্রোডাক্ট ডিটেইল মেইন ইমেজে `fetchpriority="high"`, wishlist পেজে `smart_img` resize + lazy load, related ছবিতে lazy।

**ভেরিফিকেশন:** ৯-পয়েন্ট UX স্মোক টেস্ট (AJAX JSON, fallback redirect, verified badge, ছবি resize <400KB, rating recompute 4.5, ডুপ্লিকেট ব্লক, filled heart) + আগের ৩টা সুইট সব পাস · ব্রাউজারে মোবাইল (375px) চালিয়ে toast/cart/wishlist/review স্ক্রিনশট যাচাই · toast ঠিক ৩ সেকেন্ডে removed · cart badge+total লাইভ আপডেট ✔

## ডিপ্লয়

আগের মতোই: জিপ আপলোড → `bash build.sh` / Render deploy. `.env`/Render-এ এই দুটো ভেরিয়েবল রাখুন —
- `DATABASE_URL=postgresql://...` (Neon) → লেখা/ডেটা এখানে
- `CLOUDINARY_URL=cloudinary://...` → ছবি এখানে

নতুন মাইগ্রেশন লাগবে না; `django-cloudinary-storage` requirements.txt-এ যোগ হয়েছে, deploy সময় অটো ইনস্টল হবে।

## ১০. ড্যাশবোর্ড UX + কাস্টমার পেজ কার্ড (৫ম ধাপ)

**Overview KPI কার্ড clickable:** ৮টা স্ট্যাট কার্ডই এখন link — Revenue → Analytics, Total/Pending Orders → Orders (pending ফিল্টার সহ), Customers, Active Products, Out/Low Stock → Inventory (low view), Reviews, Messages। Hover-এ lift + কোণায় arrow affordance (ক্লিকেবল বোঝা যায়)।

**My Orders কার্ড গ্রিড:** স্টোরফ্রন্ট My Orders আগে চওড়া টেবিল ছিল (মোবাইলে ভাঙত) — এখন uniform কার্ড গ্রিড: order # + status badge, তারিখ + item count, item names (fixed-height zone — ১ বা ২ item হলেও কার্ড সমান), dashed divider নিচে Total + View বাটন। Responsive: মোবাইলে ১ কলাম, বড় স্ক্রিনে auto-fill।

**Dashboard search/filter সাইজ:** সব টুলবারে search input, status select, Filter/CSV বাটন — সবাই এখন ঠিক 38px (আগে ভিন্ন ভিন্ন উচ্চতায় এলোমেলো লাগত)। ডার্ক মোডে select-ও ঠিক।

**Admin logo + name card:** সাইডবারে আগের "C&C" টেক্সটের বদলে স্টোরফ্রন্টের yarn-ball লোগো (SVG)। টপবারের name card-এ এখন full name, gradient avatar, "Superuser/Administrator" role pill — পলিশড mini-card লুক।

**Free Shipping ৳500:** `FREE_SHIPPING_THRESHOLD = 500` — announcement bar, product পেজের trust badge, cart/checkout shipping হিসাব, about/terms পেজ, chat widget — সব জায়গা এক সেটিং থেকে চলে (আগে থেকেই সব central ছিল, শুধু মান বদল)।

**My Wishlist redesign:** uniform প্রোডাক্ট কার্ড — 185px fixed-height image (cover), category label, ২-লাইন name, price (+ strike old price), নিচে Add to Cart + remove বাটন সমান লাইনে। AJAX হার্ট/remove/cart সব আগের মতো কাজ করে।

**ভেরিফিকেশন:** ৪টা স্মোক সুইট পাস · ব্রাউজারে যাচাই: KPI click → `orders?status=pending` ✓, toolbar সব 38px ✓, wishlist/my-orders কার্ড সমান সাইজ (স্ক্রিনশট) ✓, announcement "৳500" ✓।

## ১১. ব্র্যান্ড রিনেম + প্রোডাক্ট ডিটেইলস মোবাইল ফিক্স (৬ষ্ঠ ধাপ)

**সাইটের নাম "Crochet with Ema":** settings (SITE_NAME), SiteSettings model default + migration, সব টেমপ্লেট (navbar/footer/hero/meta description), seed স্ক্রিপ্ট, README/ডকুমেন্টেশন, CSS/JS হেডার কমেন্ট — মোট ২২+ স্পট বদলানো হয়েছে। ড্যাশবোর্ড sidebar ব্র্যান্ডও স্বয়ংক্রিয়ভাবে নতুন নাম দেখায় (store_name এক সেটিং থেকে আসে)। পুরনো নাম কোথাও নেই (grep ভেরিফাইড)।

**Product details মোবাইল ফিক্স (375px):**
- **Gallery**: এখন মেইন ইমেজ উপরে full-width, নিচে হরাইজন্টাল স্ক্রলিং থাম্বনেইল স্ট্রিপ (৫৪px) — আগে ৮০px সাইড কলাম মোবাইলে জায়গা নষ্ট করত
- **Horizontal overflow ফিক্স**: `g-5` gutter container padding ছাড়িয়ে ১২px পেজ-স্ক্রল তৈরি করছিল → `g-4` (যাচাই: docW 375 = winW 375)
- **Trust badges**: inline style-এর বদলে `.trust-card` ক্লাস — ৩টা কার্ড সমান উচ্চতা, compact padding, ছোট icon/text; মোবাইলে আরও টাইট
- **Type scale**: title 1.32rem, price 1.6rem — ৩৭৫px-এ ফিট
- **Qty stepper**: compact 38px — Add to Cart বাটনের জায়গা বাড়ল
- মোবাইলে গ্যালারি-ডিটেইলস ফাঁক কমানো (--bs-gutter-y), ট্যাব padding ছোট

**Free Shipping ৳500 সম্পূর্ণ:** SiteSettings model default (500) + migration (core.0002), seed_data announcement — DB-configured সাইটেও এখন ৳500 দেখায় (আগে শুধু settings.py বদলেছিল; DB ফিল্ড 1000 থাকায় badge-এ পুরনো মান দেখাচ্ছিল — ধরা পড়েছে ভিজুয়াল চেকে)।

**ভেরিফিকেশন:** ৪টা স্মোক সুইট পাস · 375px স্ক্রিনশটে গ্যালারি/ব্যাজ/টাইটেল সব ফিট, overflow শূন্য · dashboard + home-এ "Crochet with Ema" · badge "Over ৳500"।

## ১২. স্টোরফ্রন্ট দ্বিভাষিক — English ⇄ বাংলা (৭ম ধাপ)

**সুইচার:** নেভবারে কমপ্যাক্ট `EN | বাং` পিল (ডেস্কটপ + মোবাইল)। ক্লিকে `core:set_language` সেশনে ভাষা সেভ করে একই পেজে ফিরিয়ে নিয়ে যায় (open-redirect গার্ডসহ)। `<html lang>` ডায়নামিক, ফন্ট (Noto Sans Bengali) আগে থেকেই লোডেড।

**মেকানিজম:** gettext টুলচেইন ছাড়া লাইটওয়েট ডিকশনারি সিস্টেম — `core/translations.py`-তে ৩৭০+ জোড়া; `{% tr %}Add to Cart{% endtr %}` ব্লক ট্যাগ (ভ্যারিয়েবল interpolation সাপোর্ট: `{% tr n=stock %}In Stock ({n} available){% endtr %}`), `|tr` ফিল্টার (ডায়নামিক ভ্যালু — অর্ডার স্ট্যাটাস/পেমেন্ট), `|tr_html` ফিল্টার (Django ফর্ম এরর বাংলা)। ফিল্টারগুলো thread-local `core/i18n_local.py` থেকে ভাষা পড়ে (Django ফিল্টারে context পাওয়া যায় না)।

**কভারেজ:** navbar/footer/chat widget/announcement (ডিফল্ট বার্তাগুলোর বাংলা), home hero+সব সেকশন, product card, shop+ফিল্টার+sort, category, product detail (ট্যাব/রিভিউ ফর্ম/trust badge), cart (কুপন/সারাংশ/ফ্রি-শিপিং বার), checkout (সব লেবেল), order detail+confirmation, my orders, wishlist, profile+সব অ্যাকাউন্ট পেজ (পাসওয়ার্ড/OTP/ঠিকানা), blog list+detail, about/contact/FAQ (প্রশ্ন-উত্তর দুই ভাষায়)/terms/privacy (সম্পূর্ণ বাংলা প্যারা), 404/500। FAQ-র পুরনো ৳1000 টেক্সটও dynamic threshold-এ ঠিক হয়েছে।

**JavaScript:** toast + চ্যাট উইজেট (কুইক-রিপ্লাই, সব উত্তর, welcome/fallback) — সার্ভার সাইডে বর্তমান ভাষায় রেন্ডার হয়ে `CC.i18n`-এ আসে; সার্ভার মেসেজ ("X added to cart.") বাংলায় regex দিয়ে অনুবাদ হয় (`CC.t`)। চ্যাট রুল এখন বাংলা কিওয়ার্ডও বোঝে (ডেলিভারি/ট্র্যাক/ধন্যবাদ...)।

**ড্যাশবোর্ড:** ইচ্ছাকৃতভাবে ইংরেজিই থাকে — ভাষা সুইচ করলেও ড্যাশবোর্ড অপরিবর্তিত (টেস্টে যাচাই)। প্রোডাক্ট/ক্যাটাগরি/ব্লগের নাম ও বর্ণনা DB ডেটা — অ্যাডমিন যে ভাষায় লিখেছে সেটাই দেখায়।

**ভেরিফিকেশন:** `smoke_test_i18n.py` — ৪১ টেস্ট পাস (সুইচ/persist/১৫+ পেজ বাংলা/EN ফিরে/ড্যাশবোর্ড অপরিবর্তিত/guards) + আগের ৪ সুইট পাস · ব্রাউজারে সুইচার ক্লিক টেস্ট: হোম/প্রোডাক্ট পেজ (মোবাইল) বাংলা রেন্ডার স্ক্রিনশটযাচাই।

## ১৩. কার্ট + উইশলিস্ট প্রফেশনাল রিডিজাইন + 🎁 রিওয়ার্ড প্রোগ্রাম (৮ম ধাপ)

**🎁 Special Shopping Rewards (EN+BN):** কার্ট পেজের শীর্ষে ডায়নামিক রিওয়ার্ড কার্ড — ৳500+ অর্ডারে ফ্রি কী রিং, ৳1,000+ অর্ডারে ফ্রি কী রিং + ফ্রি ডেলিভারি। সাবটোটাল অনুযায়ী টিয়ার আনলক (✓ চেক-সার্কেল), পরের মাইলস্টোনে প্রোগ্রেস বার + "আর ৳X যোগ করুন" হিন্ট, সম্পূর্ণ আনলকে "সব রিওয়ার্ড আনলকড" ব্যাজ। Order Summary-তেও রিওয়ার্ড রো + চেকআউট পেজে একই রো। সব টেক্সট দ্বিভাষিক।

**ফ্রি ডেলিভারি ৳1,000:** রিওয়ার্ড কপির সাথে সামঞ্জস্যের জন্য FREE_SHIPPING_THRESHOLD 500 → 1000 (settings + SiteSettings মডেল ডিফল্ট) — কার্ট/চেকআউট শিপিং গণনা, প্রোডাক্ট ট্রাস্ট ব্যাজ, FAQ, চ্যাট উত্তর সব জায়গায় এখন ৳1,000। ডিফল্ট ঘোষণাগুলোও রিওয়ার্ড-সংযত ("৳500+ অর্ডারে ফ্রি কী রিং 🎁 / ৳1,000+ ফ্রি ডেলিভারি 🚚")।

**শপিং কার্ট রিডিজাইন:** আইটেম এখন প্রফেশনাল কার্ড — ৯৬px ছবি, ক্যাটাগরি/ভ্যারিয়েশন/একক-মূল্য চিপ, সঠিক সাইজের qty স্টেপার (আগের scale-hack বাদ), ডানদিকে line total + রিমুভ বাটন; হেডারে আইটেম-কাউন্ট ব্যাজ; Order Summary ডেস্কটপে sticky; মোবাইলে কার্ড পরিষ্কারভাবে স্ট্যাক (মোট+রিমুভ ড্যাশ-বর্ডার ফুটারে)।

**উইশলিস্ট ফিক্স:** এখন শপের হুবহু product-card গ্রিড (একই কার্ড সাইজ, সব পেজে ইউনিফর্ম) — হোভার অ্যাকশনে heart + quick view + নতুন trash (কার্ড থেকে বাদ, অ্যানিমেটেড রিমুভ + খালি হলে রিফ্রেশ)। হেডারে আইটেম-কাউন্ট ব্যাজ। wishlist view এখন wishlist_ids পাস করে (heart স্টেট সঠিক)।

**ভেরিফিকেশন:** smoke_test_i18n.py ৪৭ টেস্ট পাস (নতুন: rewards বাংলা টিয়ার কপি, cart item card, checkout rewards রো, wishlist product-grid) + আগের ৪ সুইট পাস · ব্রাউজার: কার্ট EN/BN ডেস্কটপ + মোবাইল স্ক্রিনশট, উইশলিস্ট ইউনিফর্ম কার্ড + trash অ্যাকশন যাচাই।

## ১৪. সম্পূর্ণ Authentication সিস্টেম (৯ম ধাপ)

**Google Sign-In (OAuth 2.0):** `accounts/oauth.py` — dependency-free অথরাইজেশন-কোড ফ্লো (requests): consent URL → state (সেশনে রাখা one-time anti-CSRF) → callback-এ code→token exchange → userinfo। প্রতি ইমেইলে একটাই অ্যাকাউন্ট: মিললে বিদ্যমান অ্যাকাউন্টে লগইন, না মিললে নতুন ইউজার (unusable password — পরে Forgot Password দিয়ে সেট করা যায়), `email_verified` যাচাই, cancel/error/state-mismatch — সব ক্ষেত্রে পরিষ্কার দ্বিভাষিক মেসেজ। ক্রেডেনশিয়াল env-এ (GOOGLE_CLIENT_ID/SECRET); না দিলে Google বাটন কোথাও দেখায় না — কোনো dummy button নেই।

**Forgot / Reset Password:** ইমেইল-লিংক ফ্লো (আগের অসুরক্ষিত OTP-flash ফ্লো সম্পূর্ণ সরানো): Django এর single-use token — ২ ঘণ্টায় মেয়াদ (PASSWORD_RESET_TIMEOUT), পাসওয়ার্ড বদলালেই token বাতিল। Branded bilingual HTML email (reset বাটন + মেয়াদ + ফলব্যাক লিংক)। সবসময় generic "Check Your Email" পেজ (অ্যাকাউন্ট আছে কিনা লিক হয় না); ভুল/expired/ব্যবহৃত লিংকে স্পষ্ট error + redirect; সফল রিসেটে নতুন পাসওয়ার্ড দিয়ে সাইন ইনে redirect + success টোস্ট।

**Registration & Login:** এখন email-based — username ইমেইল থেকে auto-unique, case-insensitive duplicate চেক; পাসওয়ার্ড Django validators (৮+ অক্ষর, common/numeric/similarity) — বাংলা error বার্তাসহ; দুই পাসওয়ার্ড ফিল্ডেই eye toggle; লগইনে **Remember Me** কাজ করে (চেক = ২ সপ্তাহ, না = ব্রাউজার বন্ধে শেষ) এবং লগইন identifier ইমেইল বা username দুটোই চলে; `?next=` শুধু same-site relative লিংক ফলো করে (open-redirect বন্ধ)।

**Email কনফিগ:** সব EMAIL_* env-driven (.env.example-এ নির্দেশনা) — DEBUG-এ console backend, প্রোডাকশনে SMTP (Gmail app-password গাইডসহ)। ক্রেডেনশিয়াল কোডে নেই, ফ্রন্টএন্ডে নেই।

**ভাষা:** সব auth পেজ, ফর্ম error, toast মেসেজ ও reset ইমেইল এক্টিভ ভাষায় (EN/বাং) — base.html-এর toast এখন tr ফিল্টার দিয়ে অনুবাদ হয়।

**টেস্ট:** নতুন `scripts/smoke_test_auth.py` — **৬২ টেস্ট পাস**: registration validation (৫), login/remember/email-login/next (৮), forgot-reset ফুল ফ্লো (১৩: ইমেইল ডেলিভারি, সিঙ্গেল-ইউজ রিপ্লে রিজেক্ট, tampered token, unknown email no-leak), বাংলা পেজ/মেসেজ/ইমেইল (৮), Google OAuth mocked (১৭: বাটন visibility, authorize URL+state, mismatch/cancel, success+duplicate-prevention+unverified+exchange-fail, Google-user পরে পাসওয়ার্ড সেট), সিকিউরিটি hygiene (৬)। আগের ৫ সুইটও সব পাস — কোনো regression নেই।

**ডিপ্লয়:** deployed domain-এ `.env`-এ GOOGLE_CLIENT_ID/SECRET + SMTP ভরে callback URI `https://<domain>/accounts/google/callback/` যোগ করলেই সব চালু; redirect_uri request থেকেই হিসাব হয় (HTTPS proxy header সেট আছে); DEBUG=False হলে HSTS/secure cookie/SSL redirect অটো।

## ১৫. প্রতিটি প্রোডাক্ট কার্ডে "Order Now / অর্ডার করুন" বাটন (১০ম ধাপ)

**ফাংশনাল এক্সপ্রেস-অর্ডার ফ্লো:** নতুন `store.views.order_now` (POST-only, `/shop/order-now/<id>/`) — কার্টে যোগ করে সরাসরি checkout-এ নিয়ে যায় (guest-দের জন্যও কাজ করে)। স্টক-ভিত্তিক merge (একই প্রোডাক্ট আবার অর্ডার করলে quantity বাড়ে, স্টকে cap), invalid quantity → 1, স্টক শেষ হলে error + detail-এ redirect, GET রিকোয়েস্ট 405। একই ফর্মের `formaction` দিয়ে detail পেজেও ফুল-উইডথ Order Now — qty selector ও variation সহ কাজ করে।

**কার্ড ডিজাইন (ব্র্যান্ড-সামঞ্জস্য):** প্রতিটি ইন-স্টক কার্ডে এখন দুটি স্ট্যাকড বাটন — ভরা সবুজ গ্র্যাডিয়েন্ট **অর্ডার করুন** (⚡, প্রাইমারি) + আউটলাইন **কার্টে যোগ করুন** (সেকেন্ডারি); স্টক শেষ কার্ডে শুধু ডিজেবলড "স্টকে নেই" (কোনো dummy button নেই)। `.card-cta` (flex column, margin-top:auto) — প্রাইস রো ও বাটনগুলো সব কার্ডে একই উচ্চতায় অ্যালাইন; ইমেজ 1:1 aspect-ratio + object-fit cover অপরিবর্তিত।

**মোবাইল-ফার্স্ট:** ≤576px-এ ২-কলাম গ্রিডের জন্য ৩৮px+ ট্যাপ টার্গেট, `white-space: nowrap` + ০.৭৮rem ফন্ট — বাংলা লেবেলও এক লাইনে; ট্যাবলেট/ডেস্কটপে পূর্ণ সাইজ। hover-এ ব্রাইটনেস + সূক্ষ্ম lift, ব্র্যান্ড শ্যাডো।

**দ্বিভাষিক:** "Order Now"→"অর্ডার করুন", সফল টোস্ট "কার্টে যোগ হয়েছে — নিচে অর্ডার সম্পন্ন করুন।", স্টক এরর "এই পণ্যটি এখন স্টকে নেই।" — EN/বাং সুইচ অনুযায়ী।

**টেস্ট:** নতুন `scripts/smoke_test_order_now.py` — **৩১ টেস্ট পাস**: কার্ডের উপস্থিতি (home/shop/category/best-sellers/new-arrivals), detail formaction, guest order→checkout রিডাইরেক্ট + টোস্ট + কার্ট আইটেম, merge+stock cap, invalid qty, GET 405, আউট-অফ-স্টক (কার্ডে বাটন নেই, POST guard), বাংলা লেবেল/টোস্ট, CSS রুল, add-to-cart regression। আগের ৬ সুইটও সব পাস। ব্রাউজারে ক্লিক করে যাচাই: কার্ড → checkout, কার্ট HUD আপডেট, বাংলা টোস্ট; ডেস্কটপ/ট্যাবলেট/মোবাইল স্ক্রিনশটে অ্যালাইনমেন্ট নিশ্চিত।

## ১৬. ২য় পারফরম্যান্স রাউন্ড — Hostless-এ সর্বোচ্চ স্পিড (২০২৬-১২-২৫)

**স্কোপ:** ডিজাইন/ফিচার/ওয়ার্কফ্লো ১০০% অপরিবর্তিত — শুধু স্পিড। বেঞ্চমার্ক আগে-পরে (production mode, DEBUG=False, Whitenoise manifest, লোকাল SQLite+media):

| পেজ | লোড হওয়া এসেট | আগে | পরে |
|---|---|---|---|
| Home | সব ছবি+CSS+JS | **11.42 MB** | **0.41 MB (-96%)** |
| Shop | " | 2.07 MB | 0.21 MB (-90%) |
| Best Sellers | " | 1.91 MB | 0.16 MB (-92%) |
| Product detail | " | 0.34 MB | 0.23 MB (-33%) |
| Product detail | ওয়ার্ম কুয়েরি | 8 | **5** |
| Dashboard | ওয়ার্ম কুয়েরি | 27 | **23** |

**কী করা হলো:**

1. **লোকাল মিডিয়ার WebP ভ্যারিয়েন্ট** — নতুন কমান্ড `python manage.py generate_webp` (build.sh + Procfile release-এ অটো): প্রতিটি jpg/png-এর পাশে উইডথ-ভিত্তিক WebP লেখে (`rose.600w.webp`…), `smart_img` ফিল্টার এখন ডিসপ্লে-উইডথ অনুযায়ী সবচেয়ে কাছের ভ্যারিয়েন্ট সার্ভ করে; ভ্যারিয়েন্ট না থাকলে আগের মতো অরিজিনাল (কখনো ভাঙে না)। Cloudinary মোডে আগের মতোই `f_auto,q_auto` — কিছু বদলায় না। ১.৭৭ MB ছবি এখন কার্ডে ২১ KB।
2. **হিরো ছবিতে `<picture>` + WebP** — ৩টি স্লাইডে WebP source, JPEG fallback অক্ষত (পুরনো ব্রাউজারেও আগের মতো); slide-৩ এর 1.73 MB → 83 KB।
3. **Product detail aggregate ক্যাশ (৬০s)** — summary/distribution/verified-buyer-এর ৩ কুয়েরি ওয়ার্ম হিটে শূন্য; ক্যাশ কী-তে denormalized rating ফিল্ড আছে → রিভিউ অ্যাপ্রুভ করলেই সাথে সাথে আপডেট। রিভিউ তালিকা লাইভই থাকে।
4. **Shop সাইডবার ক্যাটাগরি ক্যাশ (৫ min)** + **dashboard badge কাউন্ট ক্যাশ (৩০s)** — রিমোট DB-র প্রতি কুয়েরির RTT বাঁচে।
5. **CDN ইন্টিগ্রেশন (optional)** — `.env`-এ `CDN_URL=https://cdn.your-domain.com` দিলেই সব `{% static %}` ও `/media/` URL CDN edge থেকে যায় + `<head>`-এ preconnect; না দিলে আগের মতোই।
6. **প্রোডাকশনে /media/ সার্ভিং** — Cloudinary ছাড়া আগে production mode-এ /media/ 404 হতো; এখন Django সার্ভ করে `Cache-Control: 7 days` + conditional GET (304) সহ।
7. **RAM** — `WHITENOISE_KEEP_ONLY_FILES` (prod) + start.sh-এ Procfile-এর মতো tuned gunicorn (`--preload`, 2 workers × 2 threads, max-requests recycle, `WEB_CONCURRENCY=1` override)। PSS মেপে যাচাই: RAM আগের সমান (কোনো regression নেই), worker recycling আগের মতোই।
8. **Lazy loading ফাঁক বন্ধ** — category header/sub thumbs, blog related cover, review ফটোতে `loading="lazy"`/`decoding="async"` + `smart_img`।

**অপরিবর্তিত প্রমাণ:** ৬টি পেজের visible text বাইট-ফর-বাইট আইডেনটিক্যাল (home/shop/category/product/about/blog) · বেসলাইন বনাম অপটিমাইজড স্ক্রিনশট pixel-diff — শুধু ছবির ভেতরের কোডেক-লেভেল ডিটেল (≤0.5%), লেআউট/ডিজাইন ফারাক শূন্য · add-to-cart, newsletter, বাংলা ভাষা সুইচ, search — সব ওয়ার্কফ্লো 200/302 · `manage.py check` SQLite / Cloudinary দুই মোডেই 0 issue · `generate_webp` idempotent (দ্বিতীয়বার = 0 new)।
