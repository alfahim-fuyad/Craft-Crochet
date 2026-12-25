"""Generate WebP variants for all local media images.

Usage:
    python manage.py generate_webp            # create missing variants
    python manage.py generate_webp --rebuild  # overwrite existing variants

For every .jpg/.jpeg/.png under MEDIA_ROOT this writes width-specific WebP
siblings next to the original:

    media/products/rose.jpg  →  media/products/rose.200w.webp
                                 media/products/rose.300w.webp
                                 media/products/rose.600w.webp ...

The `smart_img` template filter then serves the closest variant at or below
the requested display width, so a 1.7 MB photo ships as a ~30-100 KB WebP.
Variants are never larger than the source (no upscaling) and are skipped when
they already exist and the source hasn't changed, so the command is idempotent
and cheap to run on every deploy (build.sh / Procfile release step).
"""
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.utils.module_loading import import_string

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    Image = None
    ImageOps = None


class Command(BaseCommand):
    help = "Create width-specific WebP siblings for every local media image."

    def add_arguments(self, parser):
        parser.add_argument(
            "--rebuild", action="store_true",
            help="Regenerate variants even if they already exist.",
        )
        parser.add_argument(
            "--quality", type=int, default=None,
            help="WebP quality (default: settings.IMAGE_QUALITY, typically 82).",
        )

    def handle(self, *args, **options):
        if Image is None:
            self.stderr.write("Pillow is required: pip install Pillow")
            return

        from store.templatetags.store_extras import WEBP_WIDTHS

        rebuild = options["rebuild"]
        quality = options["quality"] or getattr(settings, "IMAGE_QUALITY", 82)
        media_root = Path(settings.MEDIA_ROOT)
        if not media_root.is_dir():
            self.stdout.write("No MEDIA_ROOT directory — nothing to do.")
            return

        default_storage = import_string(settings.STORAGES["default"]["BACKEND"])
        if "cloudinary" in default_storage.__module__.lower():
            self.stdout.write(
                "Cloudinary storage active — images are served via f_auto/q_auto "
                "transformations, no local variants needed."
            )
            return

        sources = [
            p for p in media_root.rglob("*")
            if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")
            and not p.name.endswith(".webp")
        ]
        if not sources:
            self.stdout.write("No JPEG/PNG media images found — nothing to do.")
            return

        made = 0
        skipped = 0
        bytes_before = 0
        bytes_after = 0
        touched_files = set()

        for src in sources:
            try:
                with Image.open(src) as im:
                    im.load()
                    src_w = im.width
            except Exception as e:
                self.stderr.write(f"SKIP unreadable image {src}: {e}")
                continue

            rel = src.relative_to(media_root)
            stem = src.name.rsplit(".", 1)[0]
            generated_targets = set()

            for width in WEBP_WIDTHS:
                target_w = min(width, src_w)  # never upscale
                if target_w in generated_targets:
                    continue  # same pixel width as an already-written variant

                out_name = f"{stem}.{target_w}w.webp"
                out = src.parent / out_name
                if (not rebuild) and out.is_file() and out.stat().st_mtime >= src.stat().st_mtime:
                    skipped += 1
                    bytes_after += out.stat().st_size
                    bytes_before += src.stat().st_size
                    generated_targets.add(target_w)
                    continue

                try:
                    with Image.open(src) as im:
                        im = ImageOps.exif_transpose(im)
                        if target_w < im.width:
                            new_h = round(im.height * target_w / im.width)
                            im = im.resize((target_w, new_h), Image.LANCZOS)
                        im.save(out, "WEBP", quality=quality, method=6)
                except Exception as e:
                    self.stderr.write(f"SKIP variant {out}: {e}")
                    continue

                made += 1
                bytes_before += src.stat().st_size
                bytes_after += out.stat().st_size
                generated_targets.add(target_w)

            touched_files.add(str(rel))

        # Let the smart_img directory-listing cache see the new variants now.
        for f in touched_files:
            cache.delete(f"webp_variants:{f}")

        self.stdout.write(
            f"generate_webp: {len(sources)} source images → {made} new variants, "
            f"{skipped} already up to date, quality={quality}. "
            f"(Originals: {bytes_before / 1e6:.1f} MB → variants: {bytes_after / 1e6:.1f} MB)"
        )
