"""Scoring constants and the roll-up shared by every backend.

The per-requirement credit (direct match, recency decay, partial credit through
RELATED_TO) is computed by the backend -- in Cypher for Neo4j, in Python for the
in-memory store. Everything after that is plain arithmetic and lives here, so the
two backends cannot disagree about how rows become a score.
"""

from __future__ import annotations

from datetime import date

from .models import (
    CandidateRef,
    Counts,
    Explanation,
    JobRef,
    RawRow,
    RequirementResult,
)

HALF_LIFE_YEARS = 3.0  # recency halves every three years since the skill was last used
RECENCY_FLOOR = 0.3  # a skill never decays below this; old experience still counts
PARTIAL_CAP = 0.6  # a related skill earns at most 60% of a direct match
MUST_WEIGHT = 3.0
NICE_WEIGHT = 1.0
DAYS_PER_YEAR = 365.25
ROUND = 4
MAX_HOPS = 4  # keep in sync with the literal in cypher/learning_path.cypher


def recency(last_used: date, as_of: date) -> float:
    """Decay factor in [RECENCY_FLOOR, 1]. Mirrors the expression in match.cypher."""
    days = max(0, (as_of - last_used).days)
    return max(RECENCY_FLOOR, 0.5 ** (days / DAYS_PER_YEAR / HALF_LIFE_YEARS))


def partial_credit(edge_weight: float, neighbour_recency: float) -> float:
    return PARTIAL_CAP * edge_weight * neighbour_recency


def weight_of(must_have: bool) -> float:
    return MUST_WEIGHT if must_have else NICE_WEIGHT


def _pct(earned: float, possible: float) -> float | None:
    return round(100.0 * earned / possible, 2) if possible else None


def _summary(job: JobRef, cand: CandidateRef, score: float, c: Counts, partial, missing) -> str:
    parts = [
        f"{cand.name} scores {score:.1f}/100 for {job.title}: "
        f"{c.matched} matched, {c.partial} partial, {c.missing} missing."
    ]
    if partial:
        bridges = ", ".join(f"{p.skill} (via {p.via})" for p in partial[:3])
        parts.append(f"Related experience covers {bridges}.")
    blockers = [m.skill for m in missing if m.must_have]
    if blockers:
        parts.append("Missing must-haves: " + ", ".join(blockers) + ".")
    return " ".join(parts)


def assemble(job: JobRef, cand: CandidateRef, rows: list[RawRow], as_of: date) -> Explanation:
    results = [
        RequirementResult(
            skill=r.skill,
            must_have=r.must_have,
            level=r.level,
            status=r.status,
            credit=round(r.credit, ROUND),
            weight=weight_of(r.must_have),
            via=r.via,
            years=r.years,
            recency=None if r.recency is None else round(r.recency, ROUND),
        )
        for r in rows
    ]
    results.sort(key=lambda r: (not r.must_have, r.skill))

    def earned(items: list[RequirementResult]) -> float:
        return sum(r.weight * r.credit for r in items)

    def possible(items: list[RequirementResult]) -> float:
        return sum(r.weight for r in items)

    must = [r for r in results if r.must_have]
    nice = [r for r in results if not r.must_have]
    score = _pct(earned(results), possible(results)) or 0.0

    by_status = {
        s: [r for r in results if r.status == s] for s in ("matched", "partial", "missing")
    }
    counts = Counts(**{s: len(v) for s, v in by_status.items()})
    return Explanation(
        job=job,
        candidate=cand,
        as_of=as_of,
        score=score,
        must_have_score=_pct(earned(must), possible(must)),
        nice_to_have_score=_pct(earned(nice), possible(nice)),
        counts=counts,
        matched=by_status["matched"],
        partial=by_status["partial"],
        missing=by_status["missing"],
        summary=_summary(job, cand, score, counts, by_status["partial"], by_status["missing"]),
    )
