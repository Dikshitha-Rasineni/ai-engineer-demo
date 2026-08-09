import pytest

from src.utils.retry import retry_async


@pytest.mark.asyncio
async def test_retry_eventually_succeeds():
    attempts = 0

    async def operation():
        nonlocal attempts

        attempts += 1

        if attempts < 3:
            raise RuntimeError("temporary failure")

        return "success"

    result = await retry_async(
        operation,
        max_attempts=5,
        base_delay=0.01,
    )

    assert result == "success"
    assert attempts == 3


@pytest.mark.asyncio
async def test_retry_raises_after_max_attempts():
    attempts = 0

    async def operation():
        nonlocal attempts

        attempts += 1
        raise RuntimeError("permanent failure")

    with pytest.raises(RuntimeError):
        await retry_async(
            operation,
            max_attempts=3,
            base_delay=0.01,
        )

    assert attempts == 3