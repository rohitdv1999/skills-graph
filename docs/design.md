# Design notes

## Why a graph

Matching a candidate to a job is usually a set intersection: the skills a job lists
against the skills a resume mentions. That answers "how many keywords overlap" and
nothing else. Two things it cannot do:

- **Near misses.** A candidate who runs Kafka in production is not a stranger to
  Kinesis. Set intersection scores that as a total miss.
- **Explanations.** "62%" tells a recruiter nothing and tells a candidate even less.
  Useful output names what matched, what was bridged and through what, and what to
  learn next.

Both are questions about *paths*. "Is there a short route from something this person
knows to something this job needs?" is exactly what a graph database is for, and
Cypher states it in a line:

```cypher
(:Candidate)-[:HAS]->(:Skill)-[:RELATED_TO]-(:Skill)<-[:REQUIRES]-(:Job)
```

The same pattern, run from the other direction, produces learning paths. Run over two
jobs instead of a job and a candidate, it produces similar jobs.

## Model

```
(:Skill {name, aliases, case_sensitive})
(:Skill)-[:RELATED_TO {weight}]->(:Skill)     weight in (0, 1], stored once per pair, read undirected
(:Skill)-[:PART_OF]->(:SkillFamily {name})
(:Job {id, title, company, description})-[:REQUIRES {level, must_have}]->(:Skill)
(:Candidate {id, name, headline})-[:HAS {years, last_used}]->(:Skill)
(:Resource {id, title, kind, hours})-[:TEACHES]->(:Skill)
```

`Resource` covers courses, books and tutorials; `kind` tells them apart. `last_used`
is a Cypher `DATE`, which is what makes recency a one-line calculation in the query.

`RELATED_TO` is stored in one direction (alphabetically lower name first) and matched
with an undirected pattern, so a pair can never carry two contradictory weights.

## Scoring

For every skill `s` a job requires, with weight `w(s)` (3 for must-have, 1 for
nice-to-have), a candidate earns `credit(s)` in `[0, 1]`:

```
recency(t)   = max(floor, 0.5 ^ (years_since(t) / half_life))      floor = 0.3, half_life = 3 years
direct       = recency(last_used of s)                             if the candidate has s
partial      = cap * weight(edge) * recency(last_used of n)        best related skill n the candidate has
               with cap = 0.6
missing      = 0
```

and the job score is the weighted average, as a percentage:

```
score = 100 * sum(w(s) * credit(s)) / sum(w(s))
```

`must_have_score` and `nice_to_have_score` are the same average over each subset.
`years_since` is measured to an explicit `as_of` date (defaulting to today), which is
what makes results reproducible and testable.

### How partial credit works

A skill the candidate does not hold can still earn credit through one `RELATED_TO`
hop to a skill they *do* hold. If several neighbours qualify, the best one wins and
the explanation records it as `via`. Ties are broken by skill name so the answer is
deterministic.

The cap of 0.6 means a related skill never reaches a fresh direct match (up to 1.0).
It can, however, beat a direct skill that has decayed to the 0.3 floor: a neighbour
used last month is better evidence than the real thing last touched a decade ago.
That is deliberate.

Only one hop counts toward the score. Longer routes are what the learning path is
for.

### How recency works

Skills go stale. Credit halves every three years since `last_used`, and never falls
below a floor of 0.3, because ten-year-old experience is weaker evidence but still
evidence. A `last_used` date after `as_of` is treated as "today" (no bonus for a
future date).

### Worked example

A candidate holds Python, Kafka (both used on the as-of date), Docker (last used in
2015) and PostgreSQL. A job requires Python, Kinesis, Kubernetes (must-have) and
Terraform, PostgreSQL (nice-to-have).

| Requirement | Weight | Outcome | Credit |
|---|---|---|---|
| Python | 3 | direct, fresh | 1.0 |
| Kinesis | 3 | via Kafka, edge 0.8 | 0.6 x 0.8 x 1.0 = 0.48 |
| Kubernetes | 3 | via Docker, edge 0.7, decayed to the floor | 0.6 x 0.7 x 0.3 = 0.126 |
| Terraform | 1 | nothing related held | 0 |
| PostgreSQL | 1 | direct, fresh | 1.0 |

`score = 100 x (3 + 1.44 + 0.378 + 0 + 1) / 11 = 52.89`. This exact fixture is asserted
in `tests/test_matching.py`.

## Learning paths

For each gap (a partial or missing requirement) the service returns:

- a **path**: the shortest `RELATED_TO` route from any skill the candidate holds to the
  gap, at most four hops. For a partial match the route is the one-hop bridge already
  shown in the explanation. For a missing skill it is found with `allShortestPaths`,
  ties broken by hop count and then by the path's skill names.
- **resources** that `TEACH` the gap skill, shortest first.

The path is a study order: start from something you know, move to the adjacent skill,
and so on. It is not a prerequisite chain; the taxonomy encodes relatedness, not
dependency.

## Similar jobs

Jaccard similarity over required-skill sets: `|A and B| / |A or B|`. Skills from
the nice-to-have list count as well; the list is "what this job is about", not just
the hard requirements.

## Two backends, one answer

`Backend` is a small abstract class. `Neo4jBackend` runs the `.cypher` files in
`src/skills_graph/cypher/` with parameters only; nothing is interpolated into a query.
`MemoryBackend` implements the same queries in Python, each method naming the file it
mirrors.

The per-requirement credit (direct, recency, partial, best neighbour) is computed by
the backend, in Cypher or in Python. The roll-up from rows to a score, the explanation
text and the rounding are one shared function, `scoring.assemble`, so the backends
cannot diverge there. Constants (`half_life`, `floor`, `partial_cap`) are passed to
Cypher as parameters from `scoring.py` rather than duplicated in the query.

Two decisions keep the backends comparable:

- Everything that could depend on engine ordering is made explicit: neighbour ties by
  name, path ties by a name key, similar-job ties by id.
- Credits are rounded to four decimals in Python for both, so a one-ulp difference
  between `Math.pow` and `**` cannot show up.

The test suite runs every matching, path, similar-job, loading and API test against
the in-memory backend, and against Neo4j when `NEO4J_URI` is set. In CI the Neo4j
variants are required (`REQUIRE_NEO4J=1`) so a missing service fails the build rather
than silently skipping.

## Cypher walkthrough: `match.cypher`

The query returns one row per `REQUIRES` edge of the job.

```cypher
MATCH (:Job {id: $job_id})-[req:REQUIRES]->(s:Skill)
```

Start from the job's requirements. Everything after this runs once per requirement.

```cypher
OPTIONAL MATCH (:Candidate {id: $candidate_id})-[h:HAS]->(s)
WITH req, s, h,
     CASE WHEN h IS NULL THEN null
          ELSE toFloat(duration.inDays(h.last_used, date($as_of)).days) END AS days
WITH req, s, h,
     0.5 ^ (CASE WHEN days < 0 THEN 0.0 ELSE days END / 365.25 / $half_life) AS raw
WITH req, s, h, CASE WHEN raw < $floor THEN $floor ELSE raw END AS recency
```

Direct evidence. `OPTIONAL MATCH` keeps the requirement when the candidate lacks the
skill (`h` is null). Days since `last_used` become a decay factor, clamped at zero
(future dates) and floored. Null flows through the arithmetic, so `recency` is null
exactly when `h` is.

```cypher
OPTIONAL MATCH (:Candidate {id: $candidate_id})-[hn:HAS]->(n:Skill)-[rel:RELATED_TO]-(s)
WHERE h IS NULL
```

Related evidence, only for skills with no direct match. The `WHERE` belongs to the
`OPTIONAL MATCH`, so when `h` exists the pattern yields a single all-null row rather
than filtering the requirement out. The `-[rel:RELATED_TO]-` is undirected.

```cypher
WITH req, s, h, recency, n, rel,
     CASE WHEN n IS NULL THEN null ELSE toFloat(duration.inDays(hn.last_used, date($as_of)).days) END AS n_days
...
WITH req, s, h, recency, n,
     CASE WHEN n IS NULL THEN null
          ELSE $partial_cap * rel.weight * (decayed recency of n) END AS partial_credit
ORDER BY partial_credit DESC, n.name ASC
WITH req, s, h, recency,
     collect({via: n.name, credit: partial_credit})[0] AS best
```

Each neighbour gets `cap * edge weight * its own recency`. Ordering and taking the
first element of `collect` picks the best neighbour, with the name as the tiebreak.

```cypher
RETURN s.name AS skill, ...
       CASE WHEN h IS NOT NULL THEN 'matched'
            WHEN best.via IS NOT NULL THEN 'partial'
            ELSE 'missing' END AS status,
       CASE WHEN h IS NOT NULL THEN recency
            WHEN best.via IS NOT NULL THEN best.credit
            ELSE 0.0 END AS credit,
```

Status and credit are decided once, here.

### The other queries

- `learning_path.cypher`: `allShortestPaths((known)-[:RELATED_TO*..4]-(target))` from every
  skill the candidate has, `ORDER BY` hop count then a string key built from the node
  names, `LIMIT 1`. Variable-length bounds cannot be parameters in Cypher, so the 4 is
  a literal, mirrored by `scoring.MAX_HOPS`.
- `similar_jobs.cypher`: collects the skills two jobs share, counts each job's
  requirements, and divides.
- `load_*.cypher` / `prune_*.cypher`: `MERGE` on the unique key, `SET` the properties.
  A `prune_` statement runs before each relationship load and deletes edges that a
  re-loaded job, candidate or resource no longer lists, so editing a record and loading
  again converges instead of accumulating.
- `schema.cypher`: unique constraints on `Skill.name`, `SkillFamily.name`, `Job.id`,
  `Candidate.id`, `Resource.id`, plus indexes on `Job.company` and `Resource.kind`.
  All `IF NOT EXISTS`; they run on every start.

## Extraction

`extract.py` is rule based on purpose: deterministic, explainable, no model or network.

1. All taxonomy terms (names and aliases) compile into word-boundary regexes. Spaces and
   hyphens are interchangeable, so "fine tuning" finds "Fine-Tuning". Longer matches
   win overlaps ("Google Cloud" is one skill).
2. Terms whose lower-case form is an ordinary word ("Go", "React", "Spark", "Rust")
   match only with their exact capitalisation.
3. Negation is decided per clause. A cue before the skill ("no", "without",
   "do not require") negates it and carries across a list ("no Java, Go or Rust"),
   but stops at a contrast ("but") or a new demand ("must", "need", "strong"). Cues after
   the skill ("Java is not required") work the same way, unless a predicate sits in
   between ("Python is great, Java is not required" negates only Java).
4. Importance comes from inline cues ("a plus", "preferred", "nice to have") or a
   section heading ("Nice to have:") that applies until a blank line or a new heading.

A skill mentioned both negated and positively is reported as present: the positive
statement is the more specific evidence.

## Known limits

- The taxonomy and its edge weights are hand curated. They are a starting point, not
  ground truth.
- Extraction is lexical. It will not understand "five years of anything with a JVM".
- Level (`REQUIRES.level`) and years (`HAS.years`) are stored and returned but do not
  yet change the score.
- Only one hop contributes partial credit.
