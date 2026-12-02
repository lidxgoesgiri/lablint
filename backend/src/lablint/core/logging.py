import logging
import re
from contextlib import suppress
from pathlib import Path

import structlog

_SHARED_PROCESSORS: list[structlog.typing.Processor] = [
    structlog.contextvars.merge_contextvars,
    structlog.stdlib.add_log_level,
    structlog.stdlib.add_logger_name,
    structlog.processors.TimeStamper(fmt="iso", utc=True),
]
_PROCESS_STATUS = Path("/proc/self/status")
_CONTAINER_MEMORY = Path("/sys/fs/cgroup/memory.current")


def memory_mb(
    status: Path = _PROCESS_STATUS, container: Path = _CONTAINER_MEMORY
) -> dict[str, int]:
    """Memory of this process and of its container in MiB, where Linux exposes them."""
    found: dict[str, int] = {}
    with suppress(OSError):
        rss = re.search(r"^VmRSS:\s+(\d+) kB", status.read_text(), re.MULTILINE)
        if rss:
            found["rss_mb"] = int(rss[1]) // 1024
    with suppress(OSError, ValueError):
        found["container_mb"] = int(container.read_text()) // 2**20
    return found


def configure_logging(level: str = "INFO") -> None:
    """Write structlog and stdlib logs (uvicorn included) to stderr, one JSON object per line."""
    structlog.configure(
        processors=[*_SHARED_PROCESSORS, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    handler = logging.StreamHandler()
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=_SHARED_PROCESSORS,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.format_exc_info,
                structlog.processors.JSONRenderer(),
            ],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    # The request middleware in main.py logs every request with its request_id.
    logging.getLogger("uvicorn.access").disabled = True
