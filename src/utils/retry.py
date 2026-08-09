import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


async def retry_async(
    operation: Callable[[], Awaitable[T]],
    max_attempts: int = 5,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
) -> T:
    """
    Retry an async operation using exponential backoff and jitter.

    Delay pattern:
        base_delay * 2^attempt + random jitter

    Raises the final exception after max_attempts.
    """

    for attempt in range(max_attempts):
        try:
            return await operation()

        except Exception:
            if attempt == max_attempts - 1:
                raise

            exponential_delay = base_delay * (2 ** attempt)
            jitter = random.uniform(0, 0.5)
            delay = min(
                exponential_delay + jitter,
                max_delay,
            )

            await asyncio.sleep(delay)

    raise RuntimeError("Retry operation failed")