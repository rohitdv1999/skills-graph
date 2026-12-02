"""FastAPI application."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import Body, FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .backends import Backend, MemoryBackend, backend_from_env
from .models import Dataset, Explanation, Extraction, GapReport, SimilarJob
from .service import NotFoundError, SkillsGraph


class ExtractRequest(BaseModel):
    text: str


def create_app(backend: Backend | None = None, autoload: bool | None = None) -> FastAPI:
    """Build the app.

    With no backend given it uses Neo4j when NEO4J_URI is set, else memory. The
    in-memory graph starts empty, so it loads the bundled seed unless told not to;
    a Neo4j graph is only filled by POST /load or `skillsgraph load`.
    """
    backend = backend or backend_from_env()
    graph = SkillsGraph(backend)
    backend.ensure_schema()
    if autoload is None:
        autoload = isinstance(backend, MemoryBackend)
    if autoload:
        graph.load()

    app = FastAPI(title="skills-graph", version="0.1.0")

    @app.exception_handler(NotFoundError)
    async def _not_found(_, exc: NotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/load")
    def load(dataset: Annotated[Dataset | None, Body()] = None) -> dict[str, int]:
        """Upsert a dataset (the bundled seed when no body is sent). Idempotent."""
        return graph.load(dataset)

    @app.post("/extract", response_model=Extraction)
    def extract(req: ExtractRequest) -> Extraction:
        return graph.extract(req.text)

    @app.get("/jobs/{job_id}/match/{candidate_id}", response_model=Explanation)
    def match(job_id: str, candidate_id: str, as_of: date | None = None) -> Explanation:
        return graph.match(job_id, candidate_id, as_of)

    @app.get("/candidates/{candidate_id}/gaps", response_model=GapReport)
    def gaps(
        candidate_id: str, job: Annotated[str, Query()], as_of: date | None = None
    ) -> GapReport:
        return graph.gaps(job, candidate_id, as_of)

    @app.get("/jobs/{job_id}/similar", response_model=list[SimilarJob])
    def similar(job_id: str, limit: int = Query(5, ge=1, le=50)) -> list[SimilarJob]:
        return graph.similar(job_id, limit)

    return app


__all__ = ["create_app"]
