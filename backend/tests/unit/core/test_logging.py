from pathlib import Path

from lablint.core.logging import memory_mb


def test_memory_mb_reads_the_process_and_the_container(tmp_path: Path) -> None:
    status = tmp_path / "status"
    status.write_text("Name:\tuvicorn\nVmHWM:\t  284272 kB\nVmRSS:\t  272240 kB\n")
    container = tmp_path / "memory.current"
    container.write_text("213909504\n")

    assert memory_mb(status, container) == {"rss_mb": 265, "container_mb": 204}


def test_memory_mb_is_empty_where_linux_does_not_expose_it(tmp_path: Path) -> None:
    assert memory_mb(tmp_path / "status", tmp_path / "memory.current") == {}
