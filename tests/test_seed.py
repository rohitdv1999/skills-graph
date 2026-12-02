from collections import Counter
from datetime import date

from skills_graph.seed import load_seed
from skills_graph.service import SkillsGraph

AS_OF = date(2026, 6, 1)


def test_seed_shape():
    seed = load_seed()
    assert len(seed.skills) >= 120
    assert len(seed.jobs) == 20 and len(seed.candidates) == 5
    assert Counter(s.family for s in seed.skills).keys() == set(seed.families)
    assert all(len(j.requires) >= 5 for j in seed.jobs)


def test_seed_edges_are_canonical_and_unique():
    pairs = load_seed().related_pairs()
    assert len({(a, b) for a, b, _ in pairs}) == len(pairs)
    assert all(a < b for a, b, _ in pairs)


def test_every_skill_is_connected_to_something():
    seed = load_seed()
    linked = {s for a, b, _ in seed.related_pairs() for s in (a, b)}
    assert {s.name for s in seed.skills} - linked == set()


def test_seed_loads_and_reloads_to_the_same_counts(backend):
    g = SkillsGraph(backend)
    first = g.load()
    assert g.load() == first
    assert first["skills"] == 120 and first["jobs"] == 20 and first["candidates"] == 5
    assert first["part_of"] == first["skills"]


def test_seed_kafka_candidate_gets_partial_credit_for_kinesis(backend):
    g = SkillsGraph(backend)
    g.load()
    e = g.match("job-001", "cand-001", AS_OF)
    kinesis = next(p for p in e.partial if p.skill == "Amazon Kinesis")
    assert kinesis.via == "Apache Kafka"
    # Kafka was last used a couple of months before the as-of date: just under 0.6 * 0.8
    assert 0.46 < kinesis.credit < 0.48
    assert 0 < e.score < 100


def test_seed_gaps_come_with_paths_and_resources(backend):
    g = SkillsGraph(backend)
    g.load()
    report = g.gaps("job-001", "cand-001", AS_OF)
    assert report.gaps
    kinesis = next(x for x in report.gaps if x.skill == "Amazon Kinesis")
    assert (kinesis.path, kinesis.hops) == (["Apache Kafka", "Amazon Kinesis"], 1)
    assert [r.id for r in kinesis.resources] == ["res-001"]
