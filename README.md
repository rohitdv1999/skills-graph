# skills-graph

A skills knowledge graph that explains **why** a candidate fits a job and **what is
missing**, built on Neo4j and Cypher.

Keyword matching tells you that a resume mentions 6 of 10 skills. It cannot tell you
that someone who runs Kafka in production is a short step from a Kinesis role, that a
skill last used in 2015 should count for less than one used last month, or what to
learn first. Those are questions about paths between skills, which is what a graph is
good at. `skills-graph` models skills, jobs, candidates and learning resources as a
graph and answers with an explanation instead of a bare number.

- Skill extraction from free text with alias normalisation (`k8s` is Kubernetes) and
  negation (`no Java required` does not add Java).
- Match scoring in Cypher: must-have and nice-to-have coverage, partial credit through
  related skills, recency decay.
- An explanation object: matched, partially matched (and via which skill), missing.
- Learning paths for gaps: shortest route from what the candidate knows, plus resources
  that teach the missing skill.
- Similar jobs by shared required skills.
- Two backends behind one interface: Neo4j (all logic in `.cypher` files) and an
  in-memory twin for local runs and fast tests.

## Graph model

```mermaid
graph LR
    Candidate -- "HAS {years, last_used}" --> Skill
    Job -- "REQUIRES {level, must_have}" --> Skill
    Resource -- "TEACHES" --> Skill
    Skill -- "RELATED_TO {weight}" --> Skill
    Skill -- "PART_OF" --> SkillFamily
```

## Example explanation

`skillsgraph match job-001 cand-001 --as-of 2026-06-01` (trimmed):

```json
{
  "job": {"id": "job-001", "title": "Streaming Data Engineer", "company": "Tidepool Data"},
  "candidate": {"id": "cand-001", "name": "Maya Okafor"},
  "as_of": "2026-06-01",
  "score": 74.18,
  "must_have_score": 76.73,
  "nice_to_have_score": 55.05,
  "counts": {"matched": 4, "partial": 3, "missing": 0},
  "matched": [
    {"skill": "Python", "must_have": true, "status": "matched", "credit": 0.9806,
     "years": 6.0, "recency": 0.9806}
  ],
  "partial": [
    {"skill": "Amazon Kinesis", "must_have": true, "status": "partial", "credit": 0.4659,
     "via": "Apache Kafka"}
  ],
  "missing": [],
  "summary": "Maya Okafor scores 74.2/100 for Streaming Data Engineer: 4 matched, 3 partial, 0 missing. Related experience covers Amazon Kinesis (via Apache Kafka), ..."
}
```

Kafka is related to Kinesis with weight 0.8, the candidate last used Kafka about seven
weeks before the as-of date, so the partial credit is `0.6 x 0.8 x 0.9707 = 0.4659`.
[docs/design.md](docs/design.md) has the full formula.

## Quick start

Python 3.11 or newer.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

skillsgraph seed                                   # ids of the sample jobs and candidates
skillsgraph match job-001 cand-001 --as-of 2026-06-01
skillsgraph gaps cand-001 --job job-001
skillsgraph similar job-001
skillsgraph extract "Python and k8s required. No Java needed."
```

With no configuration this uses the in-memory backend and loads the bundled seed
(about 120 skills, 20 sample jobs, 5 candidates, 40 resources, all fictional) on each
run.

### Against Neo4j

```bash
docker run -d --name skills-neo4j -p 7687:7687 -p 7474:7474 \
  -e NEO4J_AUTH=neo4j/<choose-a-password> neo4j:5

export NEO4J_URI=bolt://localhost:7687
export NEO4J_USER=neo4j
export NEO4J_PASSWORD=<the-password-you-chose>

skillsgraph load                                   # constraints, indexes, seed data (idempotent)
skillsgraph match job-001 cand-001
```

`load` uses `MERGE` throughout, so running it again changes nothing; edit a job or
candidate and load again and stale relationships are pruned.

### API

```bash
uvicorn skills_graph.api:create_app --factory --reload
```

| Method and path | What it does |
|---|---|
| `POST /extract` | `{"text": "..."}` returns skills (with importance) and negated skills |
| `GET /jobs/{id}/match/{candidate_id}?as_of=` | the explanation object |
| `GET /candidates/{id}/gaps?job=&as_of=` | gaps with learning paths and resources |
| `GET /jobs/{id}/similar?limit=` | jobs sharing required skills |
| `POST /load` | upsert a dataset (the bundled seed when the body is empty) |
| `GET /health` | liveness |

Interactive docs are at `/docs`. Unknown ids return 404. The in-memory backend is used
unless `NEO4J_URI` is set; an app on Neo4j is filled by `POST /load` or `skillsgraph load`.

## Testing

```bash
pytest                      # in-memory backend; the Neo4j variants are skipped
ruff check . && ruff format --check .
```

The matching, path, similar-jobs, loading and API tests are parameterised over both
backends. With a Neo4j reachable they run against it too:

```bash
NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j NEO4J_PASSWORD=... pytest -m neo4j
```

Those tests remove nodes carrying this project's labels (`Skill`, `SkillFamily`, `Job`,
`Candidate`, `Resource`) before each test, so point them at a throwaway database. CI
runs them against a `neo4j:5` service container (see `.github/workflows/ci.yml`).

## Project layout

```
src/skills_graph/
  cypher/        every query the Neo4j backend runs
  backends/      Backend interface, Neo4j and in-memory implementations
  data/          seed taxonomy, related-skill edges, jobs, candidates, resources
  extract.py     alias normalisation, negation, importance
  scoring.py     constants and the roll-up shared by both backends
  service.py     match, gaps, similar, extract
  api.py  cli.py
tests/
docs/design.md
```

## Limitations and next steps

- The taxonomy and edge weights are hand curated, and small. Growing them from job
  postings (co-occurrence) is the obvious next step.
- Extraction is rule based. A model-assisted pass could handle phrasing the rules miss,
  with the rules kept as the explainable baseline.
- `level` and `years` are stored but do not yet affect the score.
- Partial credit looks one hop out; learning paths go up to four.
- Resources are a flat list; there is no notion of prerequisites between them.
- The in-memory backend loads everything into RAM and is meant for local work and tests.

## License

MIT, see [LICENSE](LICENSE).
