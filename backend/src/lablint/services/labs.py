"""Lab profiles, loaded from the seed file next to this module (ADR-14: no course setup yet)."""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from lablint.engine import Profile


class Lab(BaseModel):
    id: str
    title: str
    profile: Profile


@lru_cache
def labs() -> dict[str, Lab]:
    raw = json.loads((Path(__file__).parent / "labs.json").read_text("utf-8"))
    return {key: Lab(id=key, **value) for key, value in raw.items()}
