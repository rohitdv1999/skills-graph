"""In-memory backend: the same queries as the Cypher files, written in Python.

It exists for local runs and fast tests. Each method names the .cypher file it
mirrors; the Neo4j-marked tests hold the two to identical answers.
"""

from __future__ import annotations

from collections import deque
from datetime import date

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


class MemoryBackend(Backend):
    def __init__(self) -> None:
        self._skills: dict[str, SkillRecord] = {}
        self._families: set[str] = set()
        self._related: dict[tuple[str, str], float] = {}
        self._jobs: dict[str, dict] = {}  # id -> {title, company, requires: {skill: (level, must)}}
        self._candidates: dict[str, dict] = {}  # id -> {name, has: {skill: (years, last_used)}}
        self._resources: dict[str, dict] = {}  # id -> {title, kind, hours, teaches: set}
        self._neighbours: dict[str, dict[str, float]] = {}

    # ------------------------------------------------------------------ loading

    def ensure_schema(self) -> None:
        return None  # keys are dict keys: uniqueness is structural

    def load(self, dataset: Dataset) -> None:
        for s in dataset.skills:
            self._families.add(s.family)
            self._skills[s.name] = SkillRecord(
                name=s.name,
                family=s.family,
                aliases=list(s.aliases),
                case_sensitive=list(s.case_sensitive),
            )
        for a, b, w in dataset.related_pairs():
            self._related[(a, b)] = w
        self._neighbours = {}
        for (a, b), w in self._related.items():
            self._neighbours.setdefault(a, {})[b] = w
            self._neighbours.setdefault(b, {})[a] = w
        for j in dataset.jobs:
            self._jobs[j.id] = {
                "title": j.title,
                "company": j.company,
                "requires": {q.skill: (q.level, q.must_have) for q in j.requires},
            }
        for c in dataset.candidates:
            self._candidates[c.id] = {
                "name": c.name,
                "has": {h.skill: (h.years, h.last_used) for h in c.skills},
            }
        for r in dataset.resources:
            self._resources[r.id] = {
                "title": r.title,
                "kind": r.kind,
                "hours": r.hours,
                "teaches": set(r.teaches),
            }

    def stats(self) -> dict[str, int]:
        return {
            "skills": len(self._skills),
            "families": len(self._families),
            "jobs": len(self._jobs),
            "candidates": len(self._candidates),
            "resources": len(self._resources),
            "related_to": len(self._related),
            "part_of": len(self._skills),
            "requires": sum(len(j["requires"]) for j in self._jobs.values()),
            "has": sum(len(c["has"]) for c in self._candidates.values()),
            "teaches": sum(len(r["teaches"]) for r in self._resources.values()),
        }

    # ------------------------------------------------------------------ lookups

    def skills(self) -> list[SkillRecord]:
        return sorted(self._skills.values(), key=lambda s: s.name)

    def get_job(self, job_id: str) -> JobRef | None:
        j = self._jobs.get(job_id)
        return JobRef(id=job_id, title=j["title"], company=j["company"]) if j else None

    def get_candidate(self, candidate_id: str) -> CandidateRef | None:
        c = self._candidates.get(candidate_id)
        return CandidateRef(id=candidate_id, name=c["name"]) if c else None

    # ------------------------------------------------------------------ match.cypher

    def match_rows(self, job_id: str, candidate_id: str, as_of: date) -> list[RawRow]:
        job = self._jobs.get(job_id)
        if job is None:
            return []
        has = self._candidates.get(candidate_id, {}).get("has", {})
        rows: list[RawRow] = []
        for skill, (level, must) in job["requires"].items():
            if skill in has:
                years, last_used = has[skill]
                rec = scoring.recency(last_used, as_of)
                rows.append(
                    RawRow(
                        skill=skill,
                        level=level,
                        must_have=must,
                        status="matched",
                        credit=rec,
                        years=years,
                        recency=rec,
                    )
                )
                continue
            best: tuple[float, str] | None = None
            for neighbour, weight in self._neighbours.get(skill, {}).items():
                if neighbour not in has:
                    continue
                credit = scoring.partial_credit(weight, scoring.recency(has[neighbour][1], as_of))
                # highest credit wins; ties go to the lower skill name
                if best is None or (-credit, neighbour) < (-best[0], best[1]):
                    best = (credit, neighbour)
            if best is None:
                rows.append(
                    RawRow(skill=skill, level=level, must_have=must, status="missing", credit=0.0)
                )
            else:
                rows.append(
                    RawRow(
                        skill=skill,
                        level=level,
                        must_have=must,
                        status="partial",
                        credit=best[0],
                        via=best[1],
                    )
                )
        return rows

    # ------------------------------------------------------------------ learning_path.cypher

    def learning_path(self, candidate_id: str, target: str) -> PathResult | None:
        has = self._candidates.get(candidate_id, {}).get("has", {})
        if target not in self._skills:
            return None
        # BFS outwards from the target: dist[x] = hops from x to the target.
        dist = {target: 0}
        queue = deque([target])
        while queue:
            node = queue.popleft()
            if dist[node] == scoring.MAX_HOPS:
                continue
            for nxt in self._neighbours.get(node, {}):
                if nxt not in dist:
                    dist[nxt] = dist[node] + 1
                    queue.append(nxt)
        starts = [k for k in has if k != target and k in dist]
        if not starts:
            return None
        best_hops = min(dist[k] for k in starts)

        def walk(node: str) -> list[list[str]]:
            """Every shortest path from `node` to the target."""
            if node == target:
                return [[target]]
            return [
                [node, *rest]
                for nxt in self._neighbours.get(node, {})
                if dist.get(nxt) == dist[node] - 1
                for rest in walk(nxt)
            ]

        candidates = [p for k in starts if dist[k] == best_hops for p in walk(k)]
        best = min(candidates, key=lambda p: "".join(">" + n for n in p))
        return PathResult(path=best, hops=best_hops)

    # ------------------------------------------------------------------ resources_for.cypher

    def resources_for(self, skill: str) -> list[ResourceRef]:
        found = [
            ResourceRef(id=rid, title=r["title"], kind=r["kind"], hours=r["hours"])
            for rid, r in self._resources.items()
            if skill in r["teaches"]
        ]
        return sorted(found, key=lambda r: (r.hours, r.title))

    # ------------------------------------------------------------------ similar_jobs.cypher

    def similar_jobs(self, job_id: str, limit: int) -> list[SimilarJob]:
        job = self._jobs.get(job_id)
        if job is None:
            return []
        mine = set(job["requires"])
        out: list[SimilarJob] = []
        for oid, other in self._jobs.items():
            if oid == job_id:
                continue
            theirs = set(other["requires"])
            shared = mine & theirs
            if not shared:
                continue
            out.append(
                SimilarJob(
                    id=oid,
                    title=other["title"],
                    company=other["company"],
                    similarity=len(shared) / (len(mine) + len(theirs) - len(shared)),
                    shared=sorted(shared),
                )
            )
        out.sort(key=lambda s: (-s.similarity, s.id))
        return out[:limit]
