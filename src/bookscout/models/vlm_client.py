"""Vision Language Model client for Qwen3-VL."""

from pathlib import Path
from typing import Optional
import time

from PIL import Image
from pydantic import BaseModel

from bookscout.config import settings


class InferenceResult(BaseModel):
    """Result of a VLM inference call."""

    text: str
    elapsed_ms: float
    model_id: str


class VLMClient:
    """Client for Qwen3-VL vision-language model inference."""

    def __init__(
        self,
        model_id: Optional[str] = None,
        device: Optional[str] = None,
    ):
        self.model_id = model_id or settings.model_id
        self.device = device or settings.device
        self._model = None
        self._processor = None
        self._loaded = False

    def load(self) -> None:
        """Load model and processor into memory."""
        if self._loaded:
            return

        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        # Determine dtype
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
            self.model_id,
            torch_dtype=dtype,
            device_map=self.device,
        )
        self._loaded = True

    def unload(self) -> None:
        """Unload model from memory."""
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
        """Check if model is loaded."""
        return self._loaded

    def generate(
        self,
        image_path: Path | str,
        prompt: str,
        max_new_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> InferenceResult:
        """
        Generate text from an image and prompt.

        Args:
            image_path: Path to the image file
            prompt: Text prompt to send with the image
            max_new_tokens: Maximum tokens to generate (default from settings)
            temperature: Sampling temperature (default from settings)

        Returns:
            InferenceResult with generated text and timing
        """
        if not self._loaded:
            self.load()

        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        # Load image
        image = Image.open(image_path).convert("RGB")

        # Build message format for Qwen3-VL
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": image},
                    {"type": "text", "text": prompt},
                ],
            }
        ]

        # Process inputs
        inputs = self._processor.apply_chat_template(
            messages,
            tokenize=True,
            add_generation_prompt=True,
            return_dict=True,
            return_tensors="pt",
        )
        inputs = inputs.to(self._model.device)

        # Generate
        start_time = time.perf_counter()

        generation_kwargs = {
            "max_new_tokens": max_new_tokens or settings.max_new_tokens,
            "do_sample": settings.do_sample,
            "top_p": settings.top_p,
        }
        if temperature is not None or settings.temperature > 0:
            generation_kwargs["temperature"] = temperature or settings.temperature

        output_ids = self._model.generate(**inputs, **generation_kwargs)

        # Decode only the new tokens
        input_len = inputs["input_ids"].shape[1]
        generated_ids = output_ids[0, input_len:]
        text = self._processor.decode(generated_ids, skip_special_tokens=True)

        elapsed_ms = (time.perf_counter() - start_time) * 1000

        return InferenceResult(
            text=text.strip(),
            elapsed_ms=elapsed_ms,
            model_id=self.model_id,
        )

    def health_check(self) -> dict:
        """
        Check if model can be loaded and run inference.

        Returns:
            Dict with health status information
        """
        import torch

        result = {
            "model_id": self.model_id,
            "device_config": self.device,
            "cuda_available": torch.cuda.is_available(),
            "mps_available": hasattr(torch, "mps") and torch.backends.mps.is_available(),
            "model_loaded": self._loaded,
        }

        if self._loaded and self._model is not None:
            result["actual_device"] = str(self._model.device)

        return result


# Singleton instance
_client: Optional[VLMClient] = None


def get_vlm_client() -> VLMClient:
    """Get or create the singleton VLM client."""
    global _client
    if _client is None:
        _client = VLMClient()
    return _client
