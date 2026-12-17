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


# Reasonable hard cap for a dashboard upload (phone photos are 2-8 MB).
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

_ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp"}
_ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}


def validate_image_upload(django_file):
    """Server-side guard for files that reach storage WITHOUT a form's
    ImageField validation (e.g. the gallery multi-upload endpoint).

    Checks extension, content type, size and decodes the file with Pillow so
    a renamed .html/.svg/.exe can never be stored in /media and served back
    (stored XSS). Returns (ok, reason).
    """
    try:
        name = (django_file.name or "").lower()
        ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
        if ext not in _ALLOWED_EXT:
            return False, "Only JPG, PNG or WebP images are allowed."
        if django_file.content_type not in _ALLOWED_MIME:
            return False, "That file is not a valid image type."
        django_file.seek(0, 2)  # end
        if django_file.tell() > MAX_UPLOAD_BYTES:
            return False, "Image is larger than 10 MB."
        django_file.seek(0)
        with Image.open(django_file) as im:
            fmt = (im.format or "").upper()
            if fmt not in _SUPPORTED:
                return False, "Unsupported image format."
            im.verify()  # raises on truncated/corrupt payloads
        django_file.seek(0)
        return True, ""
    except Exception:
        return False, "The file could not be read as an image."
