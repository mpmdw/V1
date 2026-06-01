"""Tests for robust image handling (HEIC/iPhone, large photos, bad files)."""

import io

import pytest
from PIL import Image

from bookscout.extraction import extract
from bookscout.models.vlm_client import _image_to_jpeg_base64


def _make_jpeg(tmp_path, size=(4000, 3000)):
    p = tmp_path / "big.jpg"
    Image.new("RGB", size, "white").save(p, format="JPEG")
    return p


def test_downscale_large_image(tmp_path):
    p = _make_jpeg(tmp_path, (4000, 3000))
    media_type, b64 = _image_to_jpeg_base64(p, max_dim=1568)
    assert media_type == "image/jpeg"
    # Decode the result and confirm the longest side was capped.
    import base64

    img = Image.open(io.BytesIO(base64.b64decode(b64)))
    assert max(img.size) <= 1568


def test_heic_is_decodable(tmp_path):
    """iPhone HEIC photos must round-trip (regression: these used to 500 the request)."""
    pillow_heif = pytest.importorskip("pillow_heif")
    pillow_heif.register_heif_opener()
    p = tmp_path / "photo.heic"
    Image.new("RGB", (1200, 1600), "white").save(p, format="HEIF")
    media_type, b64 = _image_to_jpeg_base64(p)
    assert media_type == "image/jpeg"
    assert len(b64) > 0


def test_extract_on_corrupt_image_returns_error_not_raise(tmp_path):
    """A non-image file must yield ExtractionResult(success=False), never an exception."""
    p = tmp_path / "not_an_image.jpg"
    p.write_bytes(b"this is not an image")
    result = extract(p)
    assert result.success is False
    assert result.error
