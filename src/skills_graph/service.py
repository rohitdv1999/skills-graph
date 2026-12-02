"""Use cases on top of a backend: match, gaps, similar jobs, extraction."""

from __future__ import annotations

from datetime import date

from . import scoring
from .backends import Backend
from .extract import Extractor
from .models import Explanation, Extraction, GapItem, GapReport, SimilarJob
from .seed import load_seed


class NotFoundError(LookupError):
    """The job or candidate does not exist in the graph."""


class SkillsGraph:
    def __init__(self, backend: Backend) -> None:
        self.backend = backend
        self._extractor: Extractor | None = None

    # ------------------------------------------------------------------ data

    def load(self, dataset=None) -> dict[str, int]:
        """Upsert `dataset` (default: the bundled seed) and return graph counts."""
        self.backend.load(dataset or load_seed())
        self._extractor = None
        return self.backend.stats()

    def _job(self, job_id: str):
        job = self.backend.get_job(job_id)
        if job is None:
            raise NotFoundError(f"job {job_id!r} not found")
        return job

    def _candidate(self, candidate_id: str):
        cand = self.backend.get_candidate(candidate_id)
        if cand is None:
            raise NotFoundError(f"candidate {candidate_id!r} not found")
        return cand

    # ------------------------------------------------------------------ use cases

    def extract(self, text: str) -> Extraction:
        if self._extractor is None:
            self._extractor = Extractor(self.backend.skills())
        return self._extractor.extract(text)

    def match(self, job_id: str, candidate_id: str, as_of: date | None = None) -> Explanation:
        as_of = as_of or date.today()
        job, cand = self._job(job_id), self._candidate(candidate_id)
        rows = self.backend.match_rows(job_id, candidate_id, as_of)
        return scoring.assemble(job, cand, rows, as_of)

    def gaps(self, job_id: str, candidate_id: str, as_of: date | None = None) -> GapReport:
        """Everything the candidate lacks for the job, with a way to close each gap."""
        as_of = as_of or date.today()
        explanation = self.match(job_id, candidate_id, as_of)
        items: list[GapItem] = []
        for req in [*explanation.partial, *explanation.missing]:
            if req.via is not None:
                # A partial match already has its bridge: the related skill the
                # candidate holds is one hop from the gap, and that is the shortest path.
                path, hops = [req.via, req.skill], 1
            else:
                found = self.backend.learning_path(candidate_id, req.skill)
                path, hops = (found.path, found.hops) if found else (None, None)
            items.append(
                GapItem(
                    skill=req.skill,
                    must_have=req.must_have,
                    level=req.level,
                    status="partial" if req.status == "partial" else "missing",
                    path=path,
                    hops=hops,
                    resources=self.backend.resources_for(req.skill),
                )
            )
        items.sort(key=lambda g: (not g.must_have, g.status != "missing", g.skill))
        return GapReport(
            job=explanation.job, candidate=explanation.candidate, as_of=as_of, gaps=items
        )

    def similar(self, job_id: str, limit: int = 5) -> list[SimilarJob]:
        self._job(job_id)
        found = self.backend.similar_jobs(job_id, limit)
        return [
            s.model_copy(update={"similarity": round(s.similarity, scoring.ROUND)}) for s in found
        ]
