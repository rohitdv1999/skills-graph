"""The one interface both backends implement."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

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


class Backend(ABC):
    """Storage and query engine for the skills graph.

    Implementations must return identical results for identical data; the test
    suite runs the same assertions against each of them.
    """

    @abstractmethod
    def ensure_schema(self) -> None:
        """Create constraints and indexes. Idempotent."""

    @abstractmethod
    def load(self, dataset: Dataset) -> None:
        """Upsert a dataset. Idempotent: loading the same data twice changes nothing."""

    @abstractmethod
    def stats(self) -> dict[str, int]:
        """Node and relationship counts."""

    @abstractmethod
    def skills(self) -> list[SkillRecord]:
        """The taxonomy, ordered by name."""

    @abstractmethod
    def get_job(self, job_id: str) -> JobRef | None: ...

    @abstractmethod
    def get_candidate(self, candidate_id: str) -> CandidateRef | None: ...

    @abstractmethod
    def match_rows(self, job_id: str, candidate_id: str, as_of: date) -> list[RawRow]:
        """One row per skill the job requires: matched, partial (with `via`) or missing."""

    @abstractmethod
    def learning_path(self, candidate_id: str, target: str) -> PathResult | None:
        """Shortest RELATED_TO path from any skill the candidate has to `target`."""

    @abstractmethod
    def resources_for(self, skill: str) -> list[ResourceRef]:
        """Resources teaching `skill`, shortest first."""

    @abstractmethod
    def similar_jobs(self, job_id: str, limit: int) -> list[SimilarJob]:
        """Jobs sharing required skills, ranked by Jaccard similarity."""

    def close(self) -> None:  # pragma: no cover - nothing to release by default
        return None
