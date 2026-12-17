"""Image upload downsizing — keeps RAM, disk and page weight in check.

Dashboard staff upload phone photos that are often 2-5 MB at 3000+ px.
They are rendered at 400-900 px, so anything larger than IMAGE_MAX_SIZE
just wastes storage, bandwidth and page speed. Pillow re-encodes in place
with EXIF orientation applied (rotated phone photos used to display sideways).
"""
from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

# Cap re-encoding RAM: Pillow decompresses the whole bitmap (~W×H×3 bytes).
# A 4 MB JPEG can be ~100 MB in memory — skip absurd inputs rather than OOM.
MAX_INPUT_PIXELS = 40_000_000  # ~40 MP

_SUPPORTED = {"JPEG", "PNG", "WEBP"}


def resize_upload(field_file, max_size=None):
    """Downsize an uploaded image in place. Safe no-op for non-raster files.

    Call right after the file is saved to storage (local FileSystemStorage).
    With Cloudinary storage the file is remote; skip there — display-side
    transformations (smart_img filter) handle sizing instead.
    """
    try:
        if not field_file:
            return False
        name = (field_file.name or "").lower()
        if not name.endswith((".jpg", ".jpeg", ".png", ".webp")):
            return False
        # Cloudinary files live on a remote CDN — resizing locally cannot
        # work there (display-side smart_img handles sizing instead).
        # Detect by module path: covers cloudinary_storage.MediaCloudinaryStorage
        # AND any other cloudinary-provided storage class.
        storage_module = type(field_file.storage).__module__.lower()
        if "cloudinary" in storage_module:
            return False

        max_size = max_size or getattr(settings, "IMAGE_MAX_SIZE", (1200, 1200))
        try:
            field_file.open("rb")
            with Image.open(field_file) as im:
                fmt = (im.format or "").upper()
                if fmt not in _SUPPORTED:
                    return False
                if im.width * im.height > MAX_INPUT_PIXELS:
                    return False
                original_width = im.width
                im = ImageOps.exif_transpose(im)
                if im.mode == "RGBA" and fmt == "JPEG":
                    im = im.convert("RGB")
                im.thumbnail(max_size, Image.LANCZOS)
                if im.width >= original_width:
                    return False  # already small enough — keep the original
                buf = ContentFile(b"")
                im.save(
                    buf, fmt,
                    quality=getattr(settings, "IMAGE_QUALITY", 82),
                    optimize=True,
                )
        finally:
            field_file.close()

        # Replace the stored file under the SAME name: save() on an occupied
        # name would write a random-named copy and leave the model pointing
        # at the oversized original. Delete first, then write, so the field
        # name (and the DB row) stay valid.
        storage = field_file.storage
        storage.delete(field_file.name)
        storage.save(field_file.name, buf)
        return True
    except Exception:
        # Never let a bad upload break the request.
        return False
