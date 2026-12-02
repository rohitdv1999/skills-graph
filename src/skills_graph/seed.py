"""Load the bundled seed dataset (taxonomy, sample jobs, candidates and resources)."""

from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources
from typing import Any

from .models import Dataset


def _read(name: str) -> Any:
    return json.loads(resources.files("skills_graph.data").joinpath(name).read_text("utf-8"))


@lru_cache(maxsize=1)
def load_seed() -> Dataset:
    taxonomy = _read("skills.json")
    return Dataset(
        families=taxonomy["families"],
        skills=taxonomy["skills"],
        related=[{"a": a, "b": b, "weight": w} for a, b, w in _read("related.json")],
        jobs=[
            {
                **j,
                "requires": [
                    {"skill": s, "level": lv, "must_have": m} for s, lv, m in j["requires"]
                ],
            }
            for j in _read("jobs.json")
        ],
        candidates=[
            {**c, "skills": [{"skill": s, "years": y, "last_used": d} for s, y, d in c["skills"]]}
            for c in _read("candidates.json")
        ],
        resources=_read("resources.json"),
    )
