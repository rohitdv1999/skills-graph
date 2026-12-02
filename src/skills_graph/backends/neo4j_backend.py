"""Neo4j backend. All graph logic lives in the .cypher files next to this package."""

from __future__ import annotations

from datetime import date
from functools import cache
from importlib import resources
from typing import Any

from neo4j import Driver, GraphDatabase

from .. import scoring
from ..models import (
    CandidateRef,
    Dataset,
    JobRef,
    PathResult,
    RawRow,
    ResourceRef,
    SimilarJob,
    SkillRecord,
)
from .base import Backend


@cache
def cypher(name: str) -> str:
    """Read a query from skills_graph/cypher/<name>.cypher."""
    return resources.files("skills_graph.cypher").joinpath(f"{name}.cypher").read_text("utf-8")


def statements(name: str) -> list[str]:
    """Split a multi-statement file on ';', ignoring // comment lines."""
    body = "\n".join(
        line for line in cypher(name).splitlines() if not line.lstrip().startswith("//")
    )
    return [s.strip() for s in body.split(";") if s.strip()]


class Neo4jBackend(Backend):
    def __init__(
        self,
        uri: str,
        auth: tuple[str, str] | None = None,
        database: str | None = None,
        driver: Driver | None = None,
    ) -> None:
        self._driver = driver or GraphDatabase.driver(uri, auth=auth)
        self._database = database

    # ------------------------------------------------------------------ plumbing

    def _run(self, name: str, **params: Any) -> list[dict[str, Any]]:
        records, _, _ = self._driver.execute_query(
            cypher(name), parameters_=params, database_=self._database
        )
        return [r.data() for r in records]

    def close(self) -> None:
        self._driver.close()

    # ------------------------------------------------------------------ loading

    def ensure_schema(self) -> None:
        for stmt in statements("schema"):
            self._driver.execute_query(stmt, database_=self._database)

    def load(self, dataset: Dataset) -> None:
        self.ensure_schema()
        skills = [s.model_dump() for s in dataset.skills]
        related = [{"a": a, "b": b, "weight": w} for a, b, w in dataset.related_pairs()]
        jobs = [j.model_dump(mode="json") for j in dataset.jobs]
        candidates = [c.model_dump(mode="json") for c in dataset.candidates]
        resource_rows = [r.model_dump() for r in dataset.resources]
        steps = [
            ("load_taxonomy", skills),
            ("load_related", related),
            ("load_jobs", jobs),
            ("prune_requires", jobs),
            ("load_requires", jobs),
            ("load_candidates", candidates),
            ("prune_has", candidates),
            ("load_has", candidates),
            ("load_resources", resource_rows),
            ("prune_teaches", resource_rows),
            ("load_teaches", resource_rows),
        ]
        for name, rows in steps:
            if rows:
                self._run(name, rows=rows)

    def stats(self) -> dict[str, int]:
        return self._run("stats")[0]

    # ------------------------------------------------------------------ queries

    def skills(self) -> list[SkillRecord]:
        return [SkillRecord(**r) for r in self._run("list_skills")]

    def get_job(self, job_id: str) -> JobRef | None:
        rows = self._run("get_job", id=job_id)
        return JobRef(**rows[0]) if rows else None

    def get_candidate(self, candidate_id: str) -> CandidateRef | None:
        rows = self._run("get_candidate", id=candidate_id)
        return CandidateRef(**rows[0]) if rows else None

    def match_rows(self, job_id: str, candidate_id: str, as_of: date) -> list[RawRow]:
        rows = self._run(
            "match",
            job_id=job_id,
            candidate_id=candidate_id,
            as_of=as_of.isoformat(),
            half_life=scoring.HALF_LIFE_YEARS,
            floor=scoring.RECENCY_FLOOR,
            partial_cap=scoring.PARTIAL_CAP,
        )
        return [RawRow(**r) for r in rows]

    def learning_path(self, candidate_id: str, target: str) -> PathResult | None:
        rows = self._run("learning_path", candidate_id=candidate_id, target=target)
        return PathResult(**rows[0]) if rows else None

    def resources_for(self, skill: str) -> list[ResourceRef]:
        return [ResourceRef(**r) for r in self._run("resources_for", skill=skill)]

    def similar_jobs(self, job_id: str, limit: int) -> list[SimilarJob]:
        rows = self._run("similar_jobs", job_id=job_id, limit=limit)
        return [SimilarJob(**{**r, "shared": sorted(r["shared"])}) for r in rows]
