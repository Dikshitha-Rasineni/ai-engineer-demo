import aiohttp
import pytest

from unittest.mock import AsyncMock, MagicMock, patch

from src.llm.providers import (
    FunctionLLMProvider,
    LLMProvider,
    MockLLMProvider,
    OllamaProvider,
)


# ---------------------------------------------------------
# Base provider
# ---------------------------------------------------------

def test_llm_provider_is_abstract():
    assert issubclass(
        MockLLMProvider,
        LLMProvider,
    )


# ---------------------------------------------------------
# Mock provider
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_mock_provider():
    provider = MockLLMProvider(
        response="Summary"
    )

    result = await provider.generate(
        "Summarize this."
    )

    assert result == "Summary"


@pytest.mark.asyncio
async def test_mock_provider_default_response():
    provider = MockLLMProvider()

    result = await provider.generate(
        "Test"
    )

    assert result == "Mock LLM response"


# ---------------------------------------------------------
# Function provider
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_function_provider():
    def generate(prompt):
        return f"Processed: {prompt}"

    provider = FunctionLLMProvider(
        generate
    )

    result = await provider.generate(
        "Hello"
    )

    assert result == "Processed: Hello"


@pytest.mark.asyncio
async def test_function_provider_with_kwargs():
    def generate(
        prompt,
        temperature=0.7,
    ):
        return (
            f"{prompt}:{temperature}"
        )

    provider = FunctionLLMProvider(
        generate
    )

    result = await provider.generate(
        "Test",
        temperature=0.2,
    )

    assert result == "Test:0.2"


@pytest.mark.asyncio
async def test_async_function_provider():
    async def generate(prompt):
        return f"Async: {prompt}"

    provider = FunctionLLMProvider(
        generate
    )

    result = await provider.generate(
        "Hello"
    )

    assert result == "Async: Hello"


def test_function_provider_requires_callable():
    with pytest.raises(TypeError):
        FunctionLLMProvider(
            "not a function"
        )


# ---------------------------------------------------------
# Ollama provider configuration
# ---------------------------------------------------------

def test_ollama_provider_defaults():
    provider = OllamaProvider()

    assert provider.model == "qwen2.5:7b"

    assert (
        provider.base_url
        == "http://localhost:11434"
    )

    assert provider.timeout == 120.0


def test_ollama_provider_custom_settings():
    provider = OllamaProvider(
        model="qwen2.5:7b",
        base_url="http://example.com/",
        timeout=30,
    )

    assert provider.model == "qwen2.5:7b"

    assert (
        provider.base_url
        == "http://example.com"
    )

    assert provider.timeout == 30


# ---------------------------------------------------------
# Ollama validation
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_ollama_empty_prompt():
    provider = OllamaProvider()

    with pytest.raises(ValueError):
        await provider.generate("")


@pytest.mark.asyncio
async def test_ollama_whitespace_prompt():
    provider = OllamaProvider()

    with pytest.raises(ValueError):
        await provider.generate("   ")


# ---------------------------------------------------------
# Ollama successful request
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_ollama_generate():
    provider = OllamaProvider()

    fake_response = {
        "response": (
            "AI is transforming software."
        )
    }

    # Fake HTTP response.
    mock_response = AsyncMock()

    mock_response.status = 200

    mock_response.json.return_value = (
        fake_response
    )

    # session.post() must return an
    # asynchronous context manager.
    mock_post = MagicMock()

    mock_post.__aenter__ = AsyncMock(
        return_value=mock_response
    )

    mock_post.__aexit__ = AsyncMock(
        return_value=None
    )

    # Fake aiohttp session.
    mock_session = MagicMock()

    mock_session.post.return_value = (
        mock_post
    )

    # ClientSession itself is also an
    # asynchronous context manager.
    mock_client_session = MagicMock()

    mock_client_session.__aenter__ = AsyncMock(
        return_value=mock_session
    )

    mock_client_session.__aexit__ = AsyncMock(
        return_value=None
    )

    with patch(
        "src.llm.providers.aiohttp.ClientSession",
        return_value=mock_client_session,
    ):

        result = await provider.generate(
            "Summarize AI."
        )

    assert (
        result
        == "AI is transforming software."
    )


# ---------------------------------------------------------
# Ollama options
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_ollama_generate_passes_options():
    provider = OllamaProvider()

    fake_response = {
        "response": "Done"
    }

    mock_response = AsyncMock()

    mock_response.status = 200

    mock_response.json.return_value = (
        fake_response
    )

    mock_post = MagicMock()

    mock_post.__aenter__ = AsyncMock(
        return_value=mock_response
    )

    mock_post.__aexit__ = AsyncMock(
        return_value=None
    )

    mock_session = MagicMock()

    mock_session.post.return_value = (
        mock_post
    )

    mock_client_session = MagicMock()

    mock_client_session.__aenter__ = AsyncMock(
        return_value=mock_session
    )

    mock_client_session.__aexit__ = AsyncMock(
        return_value=None
    )

    with patch(
        "src.llm.providers.aiohttp.ClientSession",
        return_value=mock_client_session,
    ):

        result = await provider.generate(
            "Test",
            temperature=0.2,
            top_p=0.9,
            num_predict=100,
        )

    assert result == "Done"

    call = mock_session.post.call_args

    payload = call.kwargs["json"]

    assert (
        payload["model"]
        == "qwen2.5:7b"
    )

    assert payload["stream"] is False

    assert (
        payload["options"]["temperature"]
        == 0.2
    )

    assert (
        payload["options"]["top_p"]
        == 0.9
    )

    assert (
        payload["options"]["num_predict"]
        == 100
    )


# ---------------------------------------------------------
# Ollama HTTP error
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_ollama_http_error():
    provider = OllamaProvider()

    mock_response = AsyncMock()

    mock_response.status = 500

    mock_response.text.return_value = (
        "Internal server error"
    )

    mock_post = MagicMock()

    mock_post.__aenter__ = AsyncMock(
        return_value=mock_response
    )

    mock_post.__aexit__ = AsyncMock(
        return_value=None
    )

    mock_session = MagicMock()

    mock_session.post.return_value = (
        mock_post
    )

    mock_client_session = MagicMock()

    mock_client_session.__aenter__ = AsyncMock(
        return_value=mock_session
    )

    mock_client_session.__aexit__ = AsyncMock(
        return_value=None
    )

    with patch(
        "src.llm.providers.aiohttp.ClientSession",
        return_value=mock_client_session,
    ):

        with pytest.raises(RuntimeError):
            await provider.generate(
                "Test"
            )


# ---------------------------------------------------------
# Ollama connection error
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_ollama_connection_error():
    provider = OllamaProvider()

    with patch(
        "src.llm.providers.aiohttp.ClientSession",
        side_effect=aiohttp.ClientError(
            "connection failed"
        ),
    ):

        with pytest.raises(RuntimeError):
            await provider.generate(
                "Test"
            )


# ---------------------------------------------------------
# Ollama missing response
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_ollama_missing_response():
    provider = OllamaProvider()

    fake_response = {}

    mock_response = AsyncMock()

    mock_response.status = 200

    mock_response.json.return_value = (
        fake_response
    )

    mock_post = MagicMock()

    mock_post.__aenter__ = AsyncMock(
        return_value=mock_response
    )

    mock_post.__aexit__ = AsyncMock(
        return_value=None
    )

    mock_session = MagicMock()

    mock_session.post.return_value = (
        mock_post
    )

    mock_client_session = MagicMock()

    mock_client_session.__aenter__ = AsyncMock(
        return_value=mock_session
    )

    mock_client_session.__aexit__ = AsyncMock(
        return_value=None
    )

    with patch(
        "src.llm.providers.aiohttp.ClientSession",
        return_value=mock_client_session,
    ):

        with pytest.raises(RuntimeError):
            await provider.generate(
                "Test"
            )