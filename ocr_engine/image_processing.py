from PIL import Image, ImageEnhance, ImageOps


def preprocess_image_for_ocr(image: Image.Image) -> Image.Image:
    """Apply deterministic Pillow preprocessing to improve Tesseract OCR readability."""
    gray = ImageOps.grayscale(image)
    # Increase contrast slightly so faded text stands out from paper background
    enhancer = ImageEnhance.Contrast(gray)
    enhanced = enhancer.enhance(1.5)
    return enhanced
