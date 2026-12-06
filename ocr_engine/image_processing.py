from PIL import Image, ImageEnhance, ImageOps
from django.conf import settings


def preprocess_image_for_ocr(image: Image.Image) -> Image.Image:
    """Prepare a separate, bounded-size image for Tesseract without changing the source."""
    processed = ImageOps.grayscale(ImageOps.exif_transpose(image))
    max_dimension = max(1, getattr(settings, 'OCR_MAX_IMAGE_DIMENSION', 3000))
    if max(processed.size) > max_dimension:
        processed.thumbnail(
            (max_dimension, max_dimension),
            Image.Resampling.LANCZOS,
        )

    enhanced = ImageEnhance.Contrast(processed).enhance(1.5)
    enhanced = ImageEnhance.Sharpness(enhanced).enhance(1.5)
    return enhanced.point(lambda pixel: 255 if pixel >= 170 else 0)
