from abc import ABC, abstractmethod
from typing import Any

import aiohttp


class LLMProvider(ABC):
    """
    Base interface for all LLM providers.
    """

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        **kwargs: Any,
    ) -> str:
        """Generate a response from the LLM."""
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    """
    Deterministic provider used for testing.
    """

    def __init__(
        self,
        response: str = "Mock LLM response",
    ):
        self.response = response

    async def generate(
        self,
        prompt: str,
        **kwargs: Any,
    ) -> str:
        return self.response


class FunctionLLMProvider(LLMProvider):
    """
    Adapter that allows a normal Python function
    to be used as an LLM provider.
    """

    def __init__(self, function):
        if not callable(function):
            raise TypeError(
                "function must be callable"
            )

        self.function = function

    async def generate(
        self,
        prompt: str,
        **kwargs: Any,
    ) -> str:
        result = self.function(
            prompt,
            **kwargs,
        )

        if hasattr(result, "__await__"):
            result = await result

        return str(result)


class OllamaProvider(LLMProvider):
    """
    Local LLM provider using Ollama.

    No API key is required.

    Default model:
        qwen2.5:7b

    Default Ollama URL:
        http://localhost:11434
    """

    def __init__(
        self,
        model: str = "qwen2.5:7b",
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def generate(
        self,
        prompt: str,
        **kwargs: Any,
    ) -> str:
        """
        Send a prompt to the local Ollama server.
        """

        if not prompt or not str(prompt).strip():
            raise ValueError(
                "prompt cannot be empty"
            )

        payload = {
            "model": self.model,
            "prompt": str(prompt),
            "stream": False,
        }

        # Optional Ollama generation settings.
        options = {}

        supported_options = (
            "temperature",
            "top_p",
            "top_k",
            "num_predict",
            "repeat_penalty",
        )

        for key in supported_options:
            if key in kwargs:
                options[key] = kwargs[key]

        if options:
            payload["options"] = options

        timeout = aiohttp.ClientTimeout(
            total=self.timeout
        )

        try:
            async with aiohttp.ClientSession(
                timeout=timeout
            ) as session:

                async with session.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                ) as response:

                    if response.status != 200:
                        body = await response.text()

                        raise RuntimeError(
                            "Ollama request failed "
                            f"with HTTP {response.status}: "
                            f"{body}"
                        )

                    data = await response.json()

        except aiohttp.ClientError as exc:
            raise RuntimeError(
                "Could not connect to Ollama. "
                "Make sure Ollama is running."
            ) from exc

        result = data.get("response")

        if result is None:
            raise RuntimeError(
                "Ollama response did not contain "
                "'response'"
            )

        return str(result).strip()