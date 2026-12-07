"""Imported by the fork server of child.py only: the readers, loaded once for every child.

numpy is kept out. openpyxl imports it only to write numpy numbers, and numpy would start
threads in a process that forks. Without it the server also starts 0.4 s of CPU sooner.
"""

import importlib
import sys

sys.modules.setdefault("numpy", None)  # type: ignore[arg-type]  # importing numpy now fails
for name in ("docx_reader", "pdf_reader", "xlsx_reader"):
    importlib.import_module(f"lablint.ingestion.{name}")
