"""Professional, distinct cover art for the 4 seeded blog posts.

Overwrites media/blog/<slug>.svg with on-topic vector illustrations
(1200x750) in the brand palette: soft tinted background, subtle pattern,
clean central artwork. Re-run any time: python3 scripts/blog_covers_pro.py
"""
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "media", "blog")

W, H = 1200, 750


def wrap(inner: str, bg: str, pattern: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">
  <defs>
    <pattern id="dots" width="46" height="46" patternUnits="userSpaceOnUse">
      {pattern}
    </pattern>
  </defs>
  <rect width="{W}" height="{H}" fill="{bg}"/>
  <rect width="{W}" height="{H}" fill="url(#dots)"/>
  <circle cx="120" cy="640" r="230" fill="#ffffff" opacity="0.35"/>
  <circle cx="1090" cy="110" r="190" fill="#ffffff" opacity="0.35"/>
  {inner}
</svg>"""


def hearts_pattern(color: str) -> str:
    return (f'<path d="M10 14c-2-3-6-1.4-6 1.2C4 18 10 22 10 22s6-4 6-6.8C16 12.6 12 11 10 14z" '
            f'fill="none" stroke="{color}" stroke-width="1.6"/>')


def chevrons_pattern(color: str) -> str:
    return f'<path d="M6 12l6 6 6-6" fill="none" stroke="{color}" stroke-width="2"/>'


# ------------------------------------------------------------------ 1. Rose
ROSE = wrap(f"""
  <!-- stem & leaves -->
  <path d="M600 620 C596 520 604 470 600 380" stroke="#3e8e5a" stroke-width="14" fill="none" stroke-linecap="round"/>
  <path d="M600 500 C540 470 520 440 516 400 C570 410 596 440 600 500 Z" fill="#4da368"/>
  <path d="M600 560 C660 530 682 498 686 458 C630 468 604 500 600 560 Z" fill="#3e8e5a"/>
  <!-- crochet rose: layered petals -->
  <circle cx="600" cy="300" r="118" fill="#c94f6d"/>
  <circle cx="600" cy="300" r="86" fill="#d96a82"/>
  <circle cx="600" cy="300" r="56" fill="#e58ba0"/>
  <circle cx="600" cy="300" r="30" fill="#f2b7c4"/>
  <!-- petal stitches -->
  <g fill="none" stroke="#a63b56" stroke-width="5" stroke-linecap="round">
    <path d="M542 258 C560 236 640 236 658 258"/>
    <path d="M528 300 C560 284 640 284 672 300"/>
    <path d="M542 344 C566 326 634 326 658 344"/>
    <path d="M574 270 C588 260 612 260 626 270"/>
    <path d="M572 300 C586 292 614 292 628 300"/>
  </g>
  <!-- side buds -->
  <circle cx="410" cy="470" r="54" fill="#d96a82"/>
  <circle cx="410" cy="470" r="26" fill="#f2b7c4"/>
  <circle cx="800" cy="430" r="44" fill="#c94f6d"/>
  <circle cx="800" cy="430" r="20" fill="#f2b7c4"/>
  <path d="M470 500 C500 508 540 520 560 540" stroke="#3e8e5a" stroke-width="9" fill="none" stroke-linecap="round"/>
  <path d="M760 470 C736 486 700 516 686 546" stroke="#3e8e5a" stroke-width="9" fill="none" stroke-linecap="round"/>
  <!-- hook -->
  <g transform="rotate(24 980 560)">
    <rect x="966" y="470" width="26" height="210" rx="13" fill="#8a6f56"/>
    <path d="M979 470 C979 420 1010 410 1024 438 C1032 456 1022 470 1006 476"
          fill="none" stroke="#8a6f56" stroke-width="20" stroke-linecap="round"/>
  </g>
  <!-- yarn ball -->
  <circle cx="250" cy="590" r="70" fill="#4da368"/>
  <g fill="none" stroke="#3e8e5a" stroke-width="5" stroke-linecap="round">
    <path d="M195 560 C230 585 270 585 302 558"/>
    <path d="M188 600 C235 622 278 618 312 594"/>
    <path d="M212 540 C230 570 236 610 226 650"/>
    <path d="M262 528 C258 570 266 610 284 648"/>
  </g>
  <path d="M318 586 C380 560 470 556 520 584" stroke="#4da368" stroke-width="7" fill="none" stroke-linecap="round"/>
""", "#fdf0f2", hearts_pattern("#e5b7c0"))


# ------------------------------------------------------------------ 2. Gift box
GIFT = wrap(f"""
  <!-- floating hearts & confetti -->
  <g fill="none" stroke="#e58ba0" stroke-width="5" stroke-linecap="round">
    <path d="M300 170c-8-11-24-5-24 5 0 12 24 28 24 28s24-16 24-28c0-10-16-16-24-5z"/>
    <path d="M920 140c-6-9-19-4-19 4 0 9 19 22 19 22s19-13 19-22c0-8-13-13-19-4z"/>
  </g>
  <g stroke="#c9a227" stroke-width="6" stroke-linecap="round">
    <path d="M180 330l18 18M198 330l-18 18"/>
    <path d="M1010 320l16 16M1026 320l-16 16"/>
    <path d="M360 560l16 16M376 560l-16 16"/>
  </g>
  <circle cx="880" cy="560" r="10" fill="#e58ba0"/>
  <circle cx="220" cy="500" r="9" fill="#3e8e5a"/>
  <!-- box -->
  <rect x="440" y="330" width="320" height="250" rx="18" fill="#ffffff"/>
  <rect x="440" y="330" width="320" height="250" rx="18" fill="none" stroke="#eadfd2" stroke-width="3"/>
  <rect x="415" y="285" width="370" height="70" rx="16" fill="#f7f3ec"/>
  <!-- ribbon vertical -->
  <rect x="575" y="285" width="50" height="295" fill="#c0392b"/>
  <!-- bow -->
  <path d="M600 285 C560 235 470 240 470 285 C470 316 545 305 600 285 Z" fill="#d94f3d"/>
  <path d="M600 285 C640 235 730 240 730 285 C730 316 655 305 600 285 Z" fill="#d94f3d"/>
  <circle cx="600" cy="285" r="20" fill="#a93226"/>
  <!-- ribbon tails -->
  <path d="M575 580 C550 630 520 650 500 656 L575 580 Z" fill="#c0392b"/>
  <path d="M625 580 C650 630 680 650 700 656 L625 580 Z" fill="#c0392b"/>
  <!-- crochet flower tag -->
  <circle cx="820" cy="430" r="44" fill="#fff" stroke="#eadfd2" stroke-width="3"/>
  <circle cx="820" cy="430" r="16" fill="#c94f6d"/>
  <g fill="#e58ba0">
    <circle cx="800" cy="416" r="9"/><circle cx="840" cy="416" r="9"/>
    <circle cx="800" cy="444" r="9"/><circle cx="840" cy="444" r="9"/>
    <circle cx="820" cy="404" r="9"/><circle cx="820" cy="456" r="9"/>
  </g>
  <path d="M778 466 L736 520" stroke="#8a6f56" stroke-width="6" stroke-linecap="round"/>
""", "#eef6ef", hearts_pattern("#cfe2d4"))


# ------------------------------------------------------------------ 3. Yarn guide
YARN = wrap(f"""
  <!-- yarn ball 1 (sage) -->
  <circle cx="420" cy="430" r="130" fill="#4da368"/>
  <g fill="none" stroke="#3e8e5a" stroke-width="7" stroke-linecap="round">
    <path d="M315 380 C360 415 470 415 520 372"/>
    <path d="M300 445 C370 480 480 478 538 440"/>
    <path d="M336 320 C360 370 366 460 340 520"/>
    <path d="M470 308 C452 360 456 470 484 545"/>
  </g>
  <path d="M540 480 C640 520 720 540 800 528" stroke="#4da368" stroke-width="9" fill="none" stroke-linecap="round"/>
  <!-- yarn ball 2 (blush) -->
  <circle cx="760" cy="330" r="92" fill="#d96a82"/>
  <g fill="none" stroke="#c94f6d" stroke-width="6" stroke-linecap="round">
    <path d="M686 296 C716 320 806 320 832 292"/>
    <path d="M676 344 C724 368 800 366 842 338"/>
    <path d="M700 254 C714 290 716 356 700 402"/>
    <path d="M812 250 C802 292 806 356 824 408"/>
  </g>
  <path d="M676 372 C600 420 520 448 470 452" stroke="#d96a82" stroke-width="8" fill="none" stroke-linecap="round"/>
  <!-- yarn ball 3 (gold) -->
  <circle cx="900" cy="540" r="76" fill="#dfae4f"/>
  <g fill="none" stroke="#c19133" stroke-width="5" stroke-linecap="round">
    <path d="M838 512 C866 532 934 532 962 508"/>
    <path d="M830 554 C876 576 928 574 970 548"/>
    <path d="M856 478 C868 512 870 568 852 610"/>
    <path d="M944 474 C936 512 940 568 958 606"/>
  </g>
  <!-- hook -->
  <g transform="rotate(-18 1060 300)">
    <rect x="1048" y="200" width="24" height="220" rx="12" fill="#8a6f56"/>
    <path d="M1060 200 C1060 152 1092 142 1106 170 C1114 188 1104 202 1088 208"
          fill="none" stroke="#8a6f56" stroke-width="18" stroke-linecap="round"/>
  </g>
  <!-- weight labels: soft circles -->
  <g font-family="sans-serif" font-size="34" font-weight="700" text-anchor="middle">
    <circle cx="250" cy="230" r="52" fill="#ffffff" opacity="0.8"/>
    <text x="250" y="242" fill="#3e8e5a">3</text>
    <circle cx="1035" cy="600" r="52" fill="#ffffff" opacity="0.8"/>
    <text x="1035" y="612" fill="#c94f6d">4</text>
  </g>
""", "#f7f1e3", chevrons_pattern("#e3d7bd"))


# ------------------------------------------------------------------ 4. Plant hanger
PLANT = wrap(f"""
  <!-- ceiling bar -->
  <rect x="420" y="70" width="360" height="16" rx="8" fill="#8a6f56"/>
  <!-- hanger cords -->
  <g stroke="#b98a5e" stroke-width="9" fill="none" stroke-linecap="round">
    <path d="M470 86 C470 200 470 260 470 300"/>
    <path d="M560 86 C560 200 560 260 560 300"/>
    <path d="M640 86 C640 200 640 260 640 300"/>
    <path d="M730 86 C730 200 730 260 730 300"/>
    <!-- knot rings -->
    <path d="M450 310 C540 340 660 340 750 310"/>
    <path d="M470 380 C550 410 650 410 730 380"/>
  </g>
  <!-- pot -->
  <path d="M470 400 L730 400 L690 560 L510 560 Z" fill="#e58ba0"/>
  <path d="M470 400 L730 400 L718 448 L482 448 Z" fill="#d96a82"/>
  <!-- plant -->
  <g fill="#3e8e5a">
    <path d="M600 400 C560 340 540 280 560 220 C600 260 610 330 600 400 Z"/>
    <path d="M600 400 C640 340 662 282 644 224 C604 262 592 332 600 400 Z"/>
    <path d="M600 400 C580 350 560 320 520 300 C550 350 575 380 600 400 Z"/>
    <path d="M600 400 C622 350 644 320 682 302 C652 352 626 380 600 400 Z"/>
    <path d="M600 400 C600 340 600 280 600 216" stroke="#3e8e5a" stroke-width="10" stroke-linecap="round"/>
  </g>
  <circle cx="600" cy="220" r="26" fill="#4da368"/>
  <!-- hanging tail -->
  <path d="M470 400 C450 470 450 540 470 600" stroke="#b98a5e" stroke-width="8" fill="none" stroke-linecap="round"/>
  <path d="M730 400 C750 470 750 540 730 600" stroke="#b98a5e" stroke-width="8" fill="none" stroke-linecap="round"/>
  <!-- floor shelf -->
  <rect x="330" y="620" width="540" height="18" rx="9" fill="#8a6f56"/>
  <!-- small pots beside -->
  <rect x="270" y="560" width="90" height="60" rx="10" fill="#4da368"/>
  <rect x="840" y="560" width="90" height="60" rx="10" fill="#c94f6d"/>
  <path d="M315 560 C300 530 305 505 322 490 C335 512 330 540 315 560 Z" fill="#3e8e5a"/>
  <path d="M885 560 C870 530 875 505 892 490 C905 512 900 540 885 560 Z" fill="#3e8e5a"/>
""", "#f1eff7", chevrons_pattern("#d9d4e8"))


COVERS = {
    "how-to-crochet-your-first-rose-step-by-step-tutorial": ROSE,
    "5-easy-crochet-gift-ideas-for-any-occasion": GIFT,
    "beginners-guide-choosing-the-right-yarn": YARN,
    "diy-crochet-plant-hanger-bring-plants-indoors": PLANT,
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for slug, svg in COVERS.items():
        path = os.path.join(OUT, f"{slug}.svg")
        with open(path, "w") as f:
            f.write(svg)
        print("wrote", path, len(svg), "bytes")


if __name__ == "__main__":
    main()
