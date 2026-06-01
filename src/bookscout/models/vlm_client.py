"""Vision Language Model client with pluggable backends.

The default backend is **Anthropic** (Claude vision via the Messages API), so a single
``ANTHROPIC_API_KEY`` powers both page-reading and the web-search judgment. Other backends:
``openrouter`` (hosted, OpenAI-compatible) and ``transformers``/``mlx`` (local).

Downstream code should only use :class:`VLMClient` / :func:`get_vlm_client` and never care
which backend is active.
"""

from __future__ import annotations

import base64
import io
import time
from pathlib import Path

from pydantic import BaseModel

from bookscout.config import settings

# Enable HEIC/HEIF decoding (iPhone photos) if pillow-heif is installed.
try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
except Exception:  # pragma: no cover - optional dependency
    pass


class InferenceResult(BaseModel):
    """Result of a VLM inference call."""

    text: str
    elapsed_ms: float
    model_id: str


class VLMError(RuntimeError):
    """Raised when a model backend fails unrecoverably (config, network, or API error)."""


_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def _image_to_data_url(image_path: Path) -> str:
    """Read an image file and encode it as a base64 data URL (used by the OpenRouter path)."""
    mime = _MIME.get(image_path.suffix.lower(), "image/jpeg")
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _image_to_jpeg_base64(image_path: Path, max_dim: int = 1100) -> tuple[str, str]:
    """Open an image, downscale so its longest side is <= ``max_dim``, return (media_type, b64).

    Phone photos are frequently 3-12 MB and 5000px+; an unscaled image can be ~30k tokens,
    which alone trips a 30k-tokens/minute rate limit. ~1100px keeps a copyright page fully
    legible (~1.2k image tokens) while leaving headroom for the prompt and the search call.
    """
    from PIL import Image

    img = Image.open(image_path).convert("RGB")
    w, h = img.size
    scale = min(1.0, max_dim / max(w, h)) if max(w, h) else 1.0
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return "image/jpeg", base64.b64encode(buf.getvalue()).decode("ascii")


# --------------------------------------------------------------------------- #
# Backends
# --------------------------------------------------------------------------- #


class _AnthropicBackend:
    """Hosted vision inference via the Anthropic Messages API (Claude)."""

    def __init__(self, model_id: str):
        self.model_id = model_id
        self._loaded = False

    def load(self) -> None:
        if not settings.anthropic_api_key:
            raise VLMError(
                "ANTHROPIC_API_KEY is not set. Add it to your environment or a .env file "
                "(ANTHROPIC_API_KEY=sk-ant-...)."
            )
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def generate(
        self, image_path: Path, prompt: str, max_new_tokens: int, temperature: float
    ) -> str:
        import httpx

        if not self._loaded:
            self.load()

        media_type, b64 = _image_to_jpeg_base64(image_path)
        payload = {
            "model": self.model_id,
            "max_tokens": max_new_tokens,
            "temperature": temperature,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": media_type, "data": b64},
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        }
        headers = {
            "x-api-key": settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        # Retry on 429 (rate limit), honoring Retry-After, with a couple of attempts.
        resp = None
        for attempt in range(3):
            try:
                resp = httpx.post(
                    "https://api.anthropic.com/v1/messages",
                    json=payload,
                    headers=headers,
                    timeout=settings.request_timeout,
                )
            except httpx.HTTPError as e:
                raise VLMError(f"Anthropic request failed: {e}") from e
            if resp.status_code == 429 and attempt < 2:
                try:
                    wait = float(resp.headers.get("retry-after", "20"))
                except ValueError:
                    wait = 20.0
                time.sleep(min(max(wait, 5.0), 30.0))
                continue
            break

        if resp.status_code == 429:
            raise VLMError(
                "Rate limit hit (Anthropic 30k input-tokens/minute). Wait a minute and try "
                "again, or raise your plan's limit at console.anthropic.com/settings/limits."
            )
        if resp.status_code != 200:
            raise VLMError(f"Anthropic returned HTTP {resp.status_code}: {resp.text[:500]}")

        try:
            data = resp.json()
            parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
            return "".join(parts)
        except (KeyError, IndexError, ValueError) as e:
            raise VLMError(f"Unexpected Anthropic response shape: {resp.text[:500]}") from e

    def info(self) -> dict:
        return {
            "backend": "anthropic",
            "model_id": self.model_id,
            "api_key_set": bool(settings.anthropic_api_key),
        }


class _OpenRouterBackend:
    """Hosted inference via OpenRouter's OpenAI-compatible chat completions API."""

    def __init__(self, model_id: str):
        self.model_id = model_id
        self._loaded = False

    def load(self) -> None:
        if not settings.openrouter_api_key:
            raise VLMError(
                "OPENROUTER_API_KEY is not set. Add it to your environment or a .env file "
                "(OPENROUTER_API_KEY=sk-or-...), or switch BOOKSCOUT_BACKEND to another backend."
            )
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def generate(
        self, image_path: Path, prompt: str, max_new_tokens: int, temperature: float
    ) -> str:
        import httpx

        if not self._loaded:
            self.load()

        data_url = _image_to_data_url(image_path)
        payload = {
            "model": self.model_id,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                }
            ],
            "max_tokens": max_new_tokens,
            "temperature": temperature,
            "top_p": settings.top_p,
        }
        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/bookscout/bookscout",
            "X-Title": "BookScout",
        }
        url = f"{settings.openrouter_base_url.rstrip('/')}/chat/completions"

        try:
            resp = httpx.post(url, json=payload, headers=headers, timeout=settings.request_timeout)
        except httpx.HTTPError as e:
            raise VLMError(f"OpenRouter request failed: {e}") from e

        if resp.status_code != 200:
            raise VLMError(f"OpenRouter returned HTTP {resp.status_code}: {resp.text[:500]}")

        try:
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError) as e:
            raise VLMError(f"Unexpected OpenRouter response shape: {resp.text[:500]}") from e

    def info(self) -> dict:
        return {
            "backend": "openrouter",
            "model_id": self.model_id,
            "base_url": settings.openrouter_base_url,
            "api_key_set": bool(settings.openrouter_api_key),
        }


class _TransformersBackend:
    """Local inference via HuggingFace transformers (requires the `local` extra)."""

    def __init__(self, model_id: str, device: str):
        self.model_id = model_id
        self.device = device
        self._model = None
        self._processor = None
        self._loaded = False

    def load(self) -> None:
        if self._loaded:
            return
        try:
            import torch
            from transformers import AutoModelForImageTextToText, AutoProcessor
        except ImportError as e:
            raise VLMError(
                "The transformers backend requires the 'local' extra: pip install -e '.[local]'"
            ) from e

        if settings.torch_dtype == "auto":
            dtype = "auto"
        elif settings.torch_dtype == "float16":
            dtype = torch.float16
        elif settings.torch_dtype == "bfloat16":
            dtype = torch.bfloat16
        else:
            dtype = torch.float32

        self._processor = AutoProcessor.from_pretrained(self.model_id)
        self._model = AutoModelForImageTextToText.from_pretrained(
            self.model_id, torch_dtype=dtype, device_map=self.device
        )
        self._loaded = True

    def unload(self) -> None:
        if self._model is not None:
            del self._model
            del self._processor
            self._model = None
            self._processor = None
            self._loaded = False
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            elif hasattr(torch, "mps") and torch.backends.mps.is_available():
                torch.mps.empty_cache()

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def generate(
        self, image_path: Path, prompt: str, max_new_tokens: int, temperature: float
    ) -> str:
        if not self._loaded:
            self.load()
        from PIL import Image

        image = Image.open(image_path).convert("RGB")
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": image},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        inputs = self._processor.apply_chat_template(
            messages,
            tokenize=True,
            add_generation_prompt=True,
            return_dict=True,
            return_tensors="pt",
        ).to(self._model.device)

        generation_kwargs = {
            "max_new_tokens": max_new_tokens,
            "do_sample": settings.do_sample,
            "top_p": settings.top_p,
        }
        if temperature > 0:
            generation_kwargs["temperature"] = temperature

        output_ids = self._model.generate(**inputs, **generation_kwargs)
        input_len = inputs["input_ids"].shape[1]
        generated_ids = output_ids[0, input_len:]
        return self._processor.decode(generated_ids, skip_special_tokens=True).strip()

    def info(self) -> dict:
        info = {
            "backend": "transformers",
            "model_id": self.model_id,
            "device": self.device,
        }
        if self._loaded and self._model is not None:
            info["actual_device"] = str(self._model.device)
        return info


def _make_backend(backend: str, model_id: str, device: str):
    backend = backend.lower()
    if backend == "anthropic":
        return _AnthropicBackend(model_id)
    if backend == "openrouter":
        return _OpenRouterBackend(model_id)
    if backend == "transformers":
        return _TransformersBackend(model_id, device)
    if backend == "mlx":
        raise VLMError(
            "The 'mlx' backend is not implemented yet. Use 'anthropic' (default), 'openrouter', "
            "or 'transformers'."
        )
    raise VLMError(
        f"Unknown backend '{backend}'. Use 'anthropic', 'openrouter', or 'transformers'."
    )


# --------------------------------------------------------------------------- #
# Public client
# --------------------------------------------------------------------------- #


class VLMClient:
    """Backend-agnostic client for vision-language inference."""

    def __init__(
        self,
        model_id: str | None = None,
        backend: str | None = None,
        device: str | None = None,
    ):
        self.model_id = model_id or settings.model_id
        self.backend_name = backend or settings.backend
        self.device = device or settings.device
        self._backend = _make_backend(self.backend_name, self.model_id, self.device)

    def load(self) -> None:
        """Initialize the backend (validate credentials / load weights)."""
        self._backend.load()

    def unload(self) -> None:
        """Release any resources held by the backend."""
        self._backend.unload()

    @property
    def is_loaded(self) -> bool:
        return self._backend.is_loaded

    def generate(
        self,
        image_path: Path | str,
        prompt: str,
        max_new_tokens: int | None = None,
        temperature: float | None = None,
    ) -> InferenceResult:
        """Generate text from an image and prompt.

        Returns an :class:`InferenceResult` with the generated text and wall-clock timing.
        Raises :class:`VLMError` on backend/config/network failures.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        start = time.perf_counter()
        text = self._backend.generate(
            image_path,
            prompt,
            max_new_tokens or settings.max_new_tokens,
            settings.temperature if temperature is None else temperature,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000
        return InferenceResult(text=text.strip(), elapsed_ms=elapsed_ms, model_id=self.model_id)

    def health_check(self) -> dict:
        """Return backend configuration/status info (does not run inference)."""
        info = dict(self._backend.info())
        info["loaded"] = self.is_loaded
        return info


# Singleton instance
_client: VLMClient | None = None


def get_vlm_client() -> VLMClient:
    """Get or create the singleton VLM client."""
    global _client
    if _client is None:
        _client = VLMClient()
    return _client
