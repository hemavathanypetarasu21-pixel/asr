from types import SimpleNamespace

import numpy as np
import pytest
import torch
import transformers

from src.services.whisper_service import FineTunedWhisper


def test_fine_tuned_whisper_uses_cpu_float32_when_cuda_is_unavailable(monkeypatch) -> None:
    class FakeTokenizer:
        def convert_tokens_to_ids(self, token: str) -> int:
            return 0 if token == "<|startoftranscript|>" else len(token)

    class FakeProcessor:
        tokenizer = FakeTokenizer()
        feature_extractor = staticmethod(
            lambda *_args, **_kwargs: SimpleNamespace(input_features=torch.ones((1, 80, 3000)))
        )

        def batch_decode(self, _ids, skip_special_tokens: bool) -> list[str]:
            assert skip_special_tokens
            return ["test transcript"]

    class FakeModel:
        def eval(self):
            return self

        def to(self, *, device, dtype):
            self.device = device
            self.dtype = dtype
            return self

        def generate(self, features, **_kwargs):
            assert features.device == self.device
            assert features.dtype == self.dtype
            return torch.tensor([[1]])

        def __call__(self, *, input_features, decoder_input_ids):
            assert input_features.device == self.device
            assert decoder_input_ids.device == self.device
            return SimpleNamespace(logits=torch.zeros((1, 1, 1000)))

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(transformers.WhisperProcessor, "from_pretrained", lambda _path: FakeProcessor())
    monkeypatch.setattr(
        transformers.WhisperForConditionalGeneration, "from_pretrained", lambda _path: FakeModel()
    )

    model = FineTunedWhisper("unused")

    assert model.device.type == "cpu"
    assert model.dtype == torch.float32
    assert model.generate(np.ones(100, dtype=np.float32), "transcribe", "ta") == "test transcript"
    assert sum(model.language_probabilities(np.ones(100, dtype=np.float32)).values()) == pytest.approx(1.0)
