"""Data models: the loadable dataset and the result objects the service returns."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Status = Literal["matched", "partial", "missing"]


# --------------------------------------------------------------------------- dataset


class SkillSeed(BaseModel):
    name: str
    family: str
    aliases: list[str] = Field(default_factory=list)
    # Terms (the name or any alias) that must match with their exact casing,
    # because the lower-case form is also an everyday word ("Go", "React").
    case_sensitive: list[str] = Field(default_factory=list)


class RelatedSeed(BaseModel):
    a: str
    b: str
    weight: float = Field(gt=0, le=1)


class Requirement(BaseModel):
    skill: str
    level: int = Field(ge=1, le=5)
    must_have: bool = True


class JobSeed(BaseModel):
    id: str
    title: str
    company: str
    description: str = ""
    requires: list[Requirement]


class HasSkill(BaseModel):
    skill: str
    years: float = Field(ge=0)
    last_used: date


class CandidateSeed(BaseModel):
    id: str
    name: str
    headline: str = ""
    skills: list[HasSkill]


class ResourceSeed(BaseModel):
    id: str
    title: str
    kind: str
    hours: float = Field(gt=0)
    teaches: list[str]


class Dataset(BaseModel):
    """Everything `load` writes to a backend. Validated for dangling skill references."""

    families: list[str] = Field(default_factory=list)
    skills: list[SkillSeed]
    related: list[RelatedSeed] = Field(default_factory=list)
    jobs: list[JobSeed] = Field(default_factory=list)
    candidates: list[CandidateSeed] = Field(default_factory=list)
    resources: list[ResourceSeed] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_references(self) -> Dataset:
        names = [s.name for s in self.skills]
        if len(set(names)) != len(names):
            raise ValueError("duplicate skill names in taxonomy")
        known = set(names)
        refs: list[tuple[str, str]] = []
        refs += [(f"related {r.a}~{r.b}", s) for r in self.related for s in (r.a, r.b)]
        refs += [(f"job {j.id}", q.skill) for j in self.jobs for q in j.requires]
        refs += [(f"candidate {c.id}", h.skill) for c in self.candidates for h in c.skills]
        refs += [(f"resource {r.id}", s) for r in self.resources for s in r.teaches]
        missing = sorted({f"{where}: {skill}" for where, skill in refs if skill not in known})
        if missing:
            raise ValueError("unknown skills referenced: " + "; ".join(missing))
        unknown_families = {s.family for s in self.skills} - set(
            self.families or {s.family for s in self.skills}
        )
        if unknown_families:
            raise ValueError(f"unknown skill families: {sorted(unknown_families)}")
        return self

    def related_pairs(self) -> list[tuple[str, str, float]]:
        """Canonical, de-duplicated RELATED_TO edges: one direction (a < b), last weight wins."""
        edges: dict[tuple[str, str], float] = {}
        for r in self.related:
            if r.a == r.b:
                continue
            key = (r.a, r.b) if r.a < r.b else (r.b, r.a)
            edges[key] = r.weight
        return [(a, b, w) for (a, b), w in sorted(edges.items())]


# --------------------------------------------------------------------------- records


class SkillRecord(BaseModel):
    name: str
    family: str | None = None
    aliases: list[str] = Field(default_factory=list)
    case_sensitive: list[str] = Field(default_factory=list)


class JobRef(BaseModel):
    id: str
    title: str
    company: str


class CandidateRef(BaseModel):
    id: str
    name: str


class ResourceRef(BaseModel):
    id: str
    title: str
    kind: str
    hours: float


# --------------------------------------------------------------------------- match


class RawRow(BaseModel):
    """One job requirement as a backend sees it, before rounding and roll-up."""

    skill: str
    level: int
    must_have: bool
    status: Status
    credit: float
    via: str | None = None
    years: float | None = None
    recency: float | None = None


class RequirementResult(BaseModel):
    skill: str
    must_have: bool
    level: int
    status: Status
    credit: float
    weight: float
    via: str | None = None
    years: float | None = None
    recency: float | None = None


class Counts(BaseModel):
    matched: int
    partial: int
    missing: int


class Explanation(BaseModel):
    job: JobRef
    candidate: CandidateRef
    as_of: date
    score: float
    must_have_score: float | None
    nice_to_have_score: float | None
    counts: Counts
    matched: list[RequirementResult]
    partial: list[RequirementResult]
    missing: list[RequirementResult]
    summary: str


# --------------------------------------------------------------------------- gaps


class PathResult(BaseModel):
    path: list[str]
    hops: int


class GapItem(BaseModel):
    skill: str
    must_have: bool
    level: int
    status: Literal["partial", "missing"]
    path: list[str] | None = None
    hops: int | None = None
    resources: list[ResourceRef] = Field(default_factory=list)


class GapReport(BaseModel):
    job: JobRef
    candidate: CandidateRef
    as_of: date
    gaps: list[GapItem]


# --------------------------------------------------------------------------- similar / extract


class SimilarJob(BaseModel):
    id: str
    title: str
    company: str
    similarity: float
    shared: list[str]


class ExtractedSkill(BaseModel):
    skill: str
    mentions: list[str]
    importance: Literal["required", "nice_to_have"]


class NegatedSkill(BaseModel):
    skill: str
    mentions: list[str]


class Extraction(BaseModel):
    skills: list[ExtractedSkill]
    negated: list[NegatedSkill]
