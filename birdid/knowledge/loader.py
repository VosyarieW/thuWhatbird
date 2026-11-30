"""Load enriched species data into domain models."""
from __future__ import annotations

import json
from pathlib import Path

from ..domain.species import Species


def load_species(path: str | Path | None = None) -> list[Species]:
    if path is None:
        path = Path(__file__).parent / "data" / "species.json"
    else:
        path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Species.model_validate(d) for d in data]
