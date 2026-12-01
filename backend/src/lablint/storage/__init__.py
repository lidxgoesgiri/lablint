"""Short-lived local disk storage for uploaded files (ADR-11). Never served to browsers."""

from collections.abc import AsyncIterator
from pathlib import Path

from lablint.services.settings import get_run_settings


class TooLarge(Exception):
    pass


def path_for(key: str) -> Path:
    # Keys are hex IDs we generate, never user input, so they cannot escape the folder.
    return get_run_settings().storage_dir / key


async def write_limited(key: str, chunks: AsyncIterator[bytes], limit: int) -> int:
    """Write ``chunks`` to ``key``; stop and delete the file as soon as it passes ``limit``."""
    path = path_for(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    size = 0
    try:
        with path.open("wb") as f:
            async for chunk in chunks:
                size += len(chunk)
                if size > limit:
                    raise TooLarge
                f.write(chunk)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return size


def delete(key: str) -> None:
    path_for(key).unlink(missing_ok=True)
