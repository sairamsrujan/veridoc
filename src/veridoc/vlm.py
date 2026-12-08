"""Qwen3-VL-4B (4-bit MLX) helpers shared by the detectors (D5, D6) and the edit check.

The model runs locally through mlx-vlm with greedy decoding (temperature 0), so a read is
deterministic for a given image.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

MODEL_ID = "mlx-community/Qwen3-VL-4B-Instruct-4bit"

READ_DATE = "Read the date in this image exactly as printed. Reply with the date only."
READ_MRZ = ("Read the machine-readable zone line in this image exactly. It has 44 "
            "characters from A-Z, 0-9 and '<'. Reply with the 44 characters only.")
JUDGE = ("Look at the date in this crop of an identity document. Has it been digitally "
         "altered or edited? Answer yes or no.")


@dataclass
class VLM:
    model: Any
    processor: Any

    @classmethod
    def load(cls, model_id: str = MODEL_ID) -> VLM:
        from mlx_vlm import load
        model, processor = load(model_id)
        return cls(model, processor)

    @property
    def tokenizer(self):
        p = self.processor
        return p.tokenizer if hasattr(p, "tokenizer") else p

    def ask(self, prompt: str, image: str, max_tokens: int) -> tuple[str, Any]:
        """Greedy answer to `prompt` about the image file; also the last generation step."""
        from mlx_vlm import stream_generate
        from mlx_vlm.prompt_utils import apply_chat_template

        p = apply_chat_template(self.processor, self.model.config, prompt, num_images=1)
        last, text = None, ""
        for last in stream_generate(self.model, self.processor, p, image=[image],
                                    max_tokens=max_tokens, temperature=0.0):
            text += last.text
        return text, last
