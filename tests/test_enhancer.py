import io

import pytest
from PIL import Image

from enhancer import ImageValidationError, load_validated_image


def image_bytes(image: Image.Image, format: str = "PNG", **save_options) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format=format, **save_options)
    return buffer.getvalue()


def test_loads_png_with_alpha() -> None:
    source = Image.new("RGBA", (12, 8), (12, 30, 90, 100))
    result = load_validated_image(image_bytes(source))
    assert result.mode == "RGBA"
    assert result.size == (12, 8)


def test_accepts_jpeg_and_webp() -> None:
    source = Image.new("RGB", (8, 6), "red")
    assert load_validated_image(image_bytes(source, "JPEG")).size == (8, 6)
    assert load_validated_image(image_bytes(source, "WEBP")).size == (8, 6)


def test_applies_exif_orientation() -> None:
    source = Image.new("RGB", (2, 3), "blue")
    exif = Image.Exif()
    exif[274] = 6
    result = load_validated_image(image_bytes(source, exif=exif))
    assert result.size == (3, 2)


def test_rejects_upload_larger_than_10_mb() -> None:
    with pytest.raises(ImageValidationError, match="10 MB"):
        load_validated_image(b"x" * (10 * 1024 * 1024 + 1))


def test_rejects_more_than_16_megapixels() -> None:
    source = Image.new("RGB", (4001, 4000), "white")
    with pytest.raises(ImageValidationError, match="16 megapixels"):
        load_validated_image(image_bytes(source, compress_level=9))


def test_rejects_unsupported_format() -> None:
    source = image_bytes(Image.new("RGB", (4, 4), "red"), "BMP")
    with pytest.raises(ImageValidationError, match="JPG, PNG, or WEBP"):
        load_validated_image(source)
