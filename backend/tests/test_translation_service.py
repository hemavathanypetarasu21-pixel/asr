import asyncio
from types import SimpleNamespace

import pytest

from src.services import translation_service


def test_gemini_network_failure_becomes_translation_error(monkeypatch) -> None:
    class FakeModels:
        async def generate_content(self, **_kwargs):
            raise OSError("DNS resolution failed")

    class FakeClient:
        models = FakeModels()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

    monkeypatch.setattr(
        translation_service.genai,
        "Client",
        lambda **_kwargs: SimpleNamespace(aio=FakeClient()),
    )

    with pytest.raises(translation_service.TranslationError, match="could not reach Gemini"):
        asyncio.run(translation_service.translate_to_english("hello", "manglish", "gemini", "key"))
