"""Local Real-ESRGAN image enhancement helpers."""

from __future__ import annotations

import io
import os
import sys
import tempfile
import threading
import types
import urllib.error
import urllib.request
from pathlib import Path
from typing import BinaryIO

import cv2
import numpy as np
import torch
from PIL import Image, ImageOps, UnidentifiedImageError


PROJECT_DIR = Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
    APP_DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "ImageEnhancer"
else:
    APP_DATA_DIR = PROJECT_DIR
MODEL_DIR = APP_DATA_DIR / "models"
MODEL_PATH = MODEL_DIR / "RealESRGAN_x4plus.pth"
MODEL_URL = (
    "https://github.com/xinntao/Real-ESRGAN/releases/download/"
    "v0.1.0/RealESRGAN_x4plus.pth"
)
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 16_000_000
SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}

_engine = None
_load_lock = threading.Lock()


class ImageValidationError(ValueError):
    """An uploaded image is unsupported or exceeds an application limit."""


def _read_input(source: str | os.PathLike | bytes | bytearray | BinaryIO) -> bytes:
    if isinstance(source, (str, os.PathLike)):
        try:
            size = Path(source).stat().st_size
        except OSError as exc:
            raise ImageValidationError(f"Could not read the image file: {exc}") from exc
        if size > MAX_UPLOAD_BYTES:
            raise ImageValidationError("Image file is larger than the 10 MB limit.")
        try:
            return Path(source).read_bytes()
        except OSError as exc:
            raise ImageValidationError(f"Could not read the image file: {exc}") from exc
    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
    elif hasattr(source, "getvalue"):
        data = source.getvalue()
    elif hasattr(source, "read"):
        data = source.read(MAX_UPLOAD_BYTES + 1)
    else:
        raise ImageValidationError("Provide an image file or its bytes.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImageValidationError("Image file is larger than the 10 MB limit.")
    if not data:
        raise ImageValidationError("The uploaded image is empty.")
    return data


def load_validated_image(
    source: str | os.PathLike | bytes | bytearray | BinaryIO,
) -> Image.Image:
    """Read, validate, and EXIF-orient an uploaded JPG, PNG, or WEBP image."""
    data = _read_input(source)
    try:
        with Image.open(io.BytesIO(data)) as probe:
            image_format = probe.format
            width, height = probe.size
            if image_format not in SUPPORTED_FORMATS:
                raise ImageValidationError("Unsupported image format. Upload JPG, PNG, or WEBP.")
            if width * height > MAX_PIXELS:
                raise ImageValidationError(
                    "Image has more than 16 megapixels. Please upload a smaller image."
                )
            probe.verify()
        with Image.open(io.BytesIO(data)) as image:
            oriented = ImageOps.exif_transpose(image)
            oriented.load()
            if oriented.mode not in ("RGB", "RGBA"):
                # Convert palette, grayscale, CMYK, and other valid formats to a
                # color representation the Real-ESRGAN inference wrapper accepts.
                oriented = oriented.convert("RGBA" if "transparency" in image.info else "RGB")
            return oriented.copy()
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ImageValidationError(f"Could not decode this image: {exc}") from exc


def _download_model() -> Path:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.is_file() and MODEL_PATH.stat().st_size > 0:
        return MODEL_PATH

    temporary_path: Path | None = None
    try:
        request = urllib.request.Request(
            MODEL_URL,
            headers={"User-Agent": "image-enhancer-app/1.0"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=MODEL_DIR, prefix="model-", suffix=".part", delete=False
            ) as output:
                temporary_path = Path(output.name)
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
        if temporary_path.stat().st_size == 0:
            raise RuntimeError("The downloaded model file is empty.")
        temporary_path.replace(MODEL_PATH)
        return MODEL_PATH
    except (OSError, urllib.error.URLError, RuntimeError) as exc:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise RuntimeError(
            "Could not download the Real-ESRGAN model from the official release source "
            f"({MODEL_URL}): {exc}"
        ) from exc


def _patch_basicsr_torchvision_compatibility() -> None:
    """Bridge BasicSR's legacy import to current torchvision releases."""
    try:
        import torchvision.transforms.functional as functional

        try:
            __import__("torchvision.transforms.functional_tensor")
        except ModuleNotFoundError:
            compatibility_module = types.ModuleType("torchvision.transforms.functional_tensor")
            compatibility_module.rgb_to_grayscale = functional.rgb_to_grayscale
            sys.modules["torchvision.transforms.functional_tensor"] = compatibility_module
    except ImportError as exc:
        raise RuntimeError(f"Could not import torchvision required by Real-ESRGAN: {exc}") from exc


class _RealESRGANEngine:
    def __init__(self) -> None:
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.gpu = self.device.type == "cuda"
        self.tile_size = 512 if self.gpu else 256
        print(f"Real-ESRGAN using device: {self.device}", flush=True)

        model_path = _download_model()
        _patch_basicsr_torchvision_compatibility()
        try:
            from basicsr.archs.rrdbnet_arch import RRDBNet
            from realesrgan import RealESRGANer

            network = RRDBNet(
                num_in_ch=3,
                num_out_ch=3,
                num_feat=64,
                num_block=23,
                num_grow_ch=32,
                scale=4,
            )
            self.upsampler = RealESRGANer(
                scale=4,
                model_path=str(model_path),
                model=network,
                tile=self.tile_size,
                tile_pad=10,
                pre_pad=0,
                half=self.gpu,
                device=self.device,
            )
        except Exception as exc:
            raise RuntimeError(
                f"Could not load the Real-ESRGAN model at {model_path}: {exc}"
            ) from exc
        self.lock = threading.Lock()

    def enhance(self, image: Image.Image, scale: int) -> Image.Image:
        # RealESRGANer follows OpenCV's BGR/BGRA channel order.
        if image.mode == "RGBA":
            input_array = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGBA2BGRA)
        else:
            input_array = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        with self.lock:
            try:
                output, _ = self.upsampler.enhance(input_array, outscale=scale)
            except (RuntimeError, torch.cuda.OutOfMemoryError) as exc:
                is_cuda_oom = self.gpu and (
                    isinstance(exc, torch.cuda.OutOfMemoryError)
                    or "out of memory" in str(exc).lower()
                )
                if not is_cuda_oom:
                    raise RuntimeError(f"Real-ESRGAN inference failed: {exc}") from exc
                self.tile_size = 256
                self.upsampler.tile_size = self.tile_size
                torch.cuda.empty_cache()
                try:
                    output, _ = self.upsampler.enhance(input_array, outscale=scale)
                except Exception as retry_exc:
                    raise RuntimeError(
                        "CUDA ran out of memory using both 512-pixel and 256-pixel tiles. "
                        "Try a smaller image or run this app on CPU."
                    ) from retry_exc
        if output.ndim == 3 and output.shape[2] == 4:
            output = cv2.cvtColor(output, cv2.COLOR_BGRA2RGBA)
        else:
            output = cv2.cvtColor(output, cv2.COLOR_BGR2RGB)
        result = Image.fromarray(output)
        expected_size = (image.width * scale, image.height * scale)
        if result.size != expected_size:
            # The upsampler's outscale normally guarantees this; normalize only
            # minor model-wrapper rounding without changing aspect ratio.
            result = result.resize(expected_size, Image.Resampling.LANCZOS)
        return result


def get_engine() -> _RealESRGANEngine:
    """Return the process-wide model instance, loading it only on first use."""
    global _engine
    if _engine is None:
        with _load_lock:
            if _engine is None:
                _engine = _RealESRGANEngine()
    return _engine


def load_model() -> Path:
    """Load the shared model and return its weight path (useful for diagnostics)."""
    get_engine()
    return MODEL_PATH


def enhance_image(
    source: str | os.PathLike | bytes | bytearray | BinaryIO,
    scale: int = 4,
) -> Image.Image:
    """Validate and upscale one image locally, returning a Pillow image."""
    if scale not in (2, 4):
        raise ValueError("Scale must be either 2 or 4.")
    image = load_validated_image(source)
    try:
        return get_engine().enhance(image, scale)
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Could not enhance the image: {exc}") from exc
