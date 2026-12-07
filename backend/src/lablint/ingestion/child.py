"""Read DOCX, PDF and XLSX in a child process whose memory is capped (Linux only).

The XML and PDF parsers can allocate hundreds of MB for a small made-up file before any limit
of ours sees what they build. In the API process that takes every run in flight down with it;
in a child it only rejects the file. Children are forked from a server that loaded the readers
once (fork_server.py), so a file costs a fork, not a new interpreter. CSV stays in the API
process: what its reader holds grows with the file size, which is capped.
"""

import json
import multiprocessing
import signal
import sys
from contextlib import suppress
from multiprocessing.connection import Connection
from pathlib import Path

from lablint.ingestion.document_model import DocumentModel, FileKind
from lablint.ingestion.limits import RejectedFile

# Only Linux caps the memory of a process the way this needs. Elsewhere files are read in-process.
ENABLED = sys.platform == "linux"
# Memory a child may allocate. The most a file inside the other limits was measured to need is
# 100 MB (cell formats at the XML limit). Two children at the cap fit in 512 MB next to the
# idle API process.
MEMORY_MB = 128
# Allowed on top of the parse timeout, for the fork and for the result to arrive.
MARGIN_S = 5.0
TOO_MUCH_MEMORY = "Reading the file takes more memory than allowed."
_DOCUMENT, _REJECTED = b"d", b"r"


def read(path: Path, kind: FileKind, timeout: float) -> DocumentModel:
    """Read the file in a child. Raises RejectedFile, or RuntimeError if the child failed."""
    if sys.platform != "linux":
        raise RuntimeError("Files are read in a child process on Linux only.")
    context = multiprocessing.get_context("forkserver")
    context.set_forkserver_preload(["lablint.ingestion.fork_server"])
    receive, send = context.Pipe(duplex=False)
    process = context.Process(
        target=_read, args=(path, kind, timeout, MEMORY_MB, send), daemon=True
    )
    process.start()
    send.close()
    try:
        if not receive.poll(timeout + MARGIN_S):
            process.kill()  # stuck in one call that never looks at the deadline
            raise RejectedFile("parse_timeout", "Reading the file took too long.")
        try:
            result = receive.recv_bytes()
        except EOFError:  # the child died before it could answer
            result = b""
    finally:
        receive.close()
        process.join()
    tag, body = result[:1], result[1:]
    if tag == _DOCUMENT:
        return DocumentModel.model_validate_json(body)
    if tag == _REJECTED:
        reason, message = json.loads(body)
        raise RejectedFile(reason, message)
    # The kernel kills a child when the container runs out of memory; Rust code aborts.
    if process.exitcode in (-signal.SIGKILL, -signal.SIGABRT):
        raise RejectedFile("too_large", TOO_MUCH_MEMORY)
    raise RuntimeError(f"Reading {path.name} failed in a child process: exit {process.exitcode}.")


def _read(path: Path, kind: FileKind, timeout: float, memory_mb: int, send: Connection) -> None:
    """In the child: read the file under the memory cap, send the document or the rejection."""
    from lablint.ingestion import read_here  # loaded by the fork server already

    _cap_memory(memory_mb)
    try:
        result = _DOCUMENT + read_here(path, kind, timeout).model_dump_json().encode()
    except MemoryError:
        # shortcut: libxml2 out of memory raises a parse error, so a DOCX over the cap is rejected
        # as unsupported_type. Tell the two apart if a real report ever gets there.
        rejection = ["too_large", TOO_MUCH_MEMORY]
    except RejectedFile as exc:
        rejection = [exc.reason, exc.message]
    else:
        send.send_bytes(result)
        return
    send.send_bytes(_REJECTED + json.dumps(rejection).encode())


def _cap_memory(memory_mb: int) -> None:
    """Cap what this process may allocate from now on."""
    if sys.platform != "linux":
        raise RuntimeError("Memory is capped on Linux only.")
    import resource

    limit = _data_bytes() + memory_mb * 2**20
    resource.setrlimit(resource.RLIMIT_DATA, (limit, limit))
    # Should the container run out of memory all the same, the kernel kills a child first.
    with suppress(OSError):
        Path("/proc/self/oom_score_adj").write_text("1000")


def _data_bytes() -> int:
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmData:"):
            return int(line.split()[1]) * 1024
    raise LookupError("VmData")
