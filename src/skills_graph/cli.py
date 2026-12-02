"""`skillsgraph` command line."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from .backends import backend_from_env
from .seed import load_seed
from .service import NotFoundError, SkillsGraph


def _dump(obj) -> None:
    payload = obj.model_dump(mode="json") if hasattr(obj, "model_dump") else obj
    if isinstance(payload, list):
        payload = [p.model_dump(mode="json") if hasattr(p, "model_dump") else p for p in obj]
    print(json.dumps(payload, indent=2))


def _graph(autoload: bool = True) -> SkillsGraph:
    backend = backend_from_env()
    backend.ensure_schema()
    graph = SkillsGraph(backend)
    # A memory backend dies with the process, so commands that read it load the seed first.
    if autoload and not backend.stats()["skills"]:
        graph.load()
    return graph


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="skillsgraph",
        description="Skills knowledge graph. Set NEO4J_URI (and NEO4J_USER / NEO4J_PASSWORD) "
        "to use Neo4j; otherwise an in-memory graph is used.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("load", help="load the bundled seed data (idempotent)")
    sub.add_parser("seed", help="list the job and candidate ids in the bundled seed")

    m = sub.add_parser("match", help="explain how a candidate fits a job")
    m.add_argument("job")
    m.add_argument("candidate")
    m.add_argument("--as-of", type=date.fromisoformat, default=None)

    g = sub.add_parser("gaps", help="learning path for what a candidate is missing")
    g.add_argument("candidate")
    g.add_argument("--job", required=True)
    g.add_argument("--as-of", type=date.fromisoformat, default=None)

    s = sub.add_parser("similar", help="jobs that share required skills")
    s.add_argument("job")
    s.add_argument("--limit", type=int, default=5)

    e = sub.add_parser("extract", help="extract skills from text (argument or stdin)")
    e.add_argument("text", nargs="?")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "seed":
            seed = load_seed()
            _dump(
                {
                    "jobs": [
                        {"id": j.id, "title": j.title, "company": j.company} for j in seed.jobs
                    ],
                    "candidates": [{"id": c.id, "name": c.name} for c in seed.candidates],
                }
            )
        elif args.command == "load":
            graph = _graph(autoload=False)
            _dump(graph.load())
        elif args.command == "match":
            _dump(_graph().match(args.job, args.candidate, args.as_of))
        elif args.command == "gaps":
            _dump(_graph().gaps(args.job, args.candidate, args.as_of))
        elif args.command == "similar":
            _dump(_graph().similar(args.job, args.limit))
        elif args.command == "extract":
            text = args.text if args.text is not None else sys.stdin.read()
            _dump(_graph().extract(text))
    except NotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
