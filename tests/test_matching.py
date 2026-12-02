from datetime import date

import pytest

from skills_graph.service import NotFoundError

from .fixtures import AS_OF


def by_skill(items):
    return {i.skill: i for i in items}


def test_explanation_for_known_fixture(graph):
    e = graph.match("j1", "c1", AS_OF)

    assert (e.job.id, e.candidate.id) == ("j1", "c1")
    assert [m.skill for m in e.matched] == ["Python", "PostgreSQL"]
    assert [p.skill for p in e.partial] == ["Amazon Kinesis", "Kubernetes"]
    assert [m.skill for m in e.missing] == ["Terraform"]
    assert e.counts.model_dump() == {"matched": 2, "partial": 2, "missing": 1}

    # Python and PostgreSQL were used on the as-of date: full credit.
    assert by_skill(e.matched)["Python"].credit == 1.0
    assert by_skill(e.matched)["Python"].years == 6

    # Kinesis is bridged by Kafka: 0.6 cap * 0.8 edge * 1.0 recency.
    kinesis = by_skill(e.partial)["Amazon Kinesis"]
    assert (kinesis.via, kinesis.credit) == ("Apache Kafka", 0.48)

    # Kubernetes is bridged by a Docker that decayed to the 0.3 floor: 0.6 * 0.7 * 0.3.
    k8s = by_skill(e.partial)["Kubernetes"]
    assert (k8s.via, k8s.credit) == ("Docker", 0.126)

    assert by_skill(e.missing)["Terraform"].credit == 0.0

    # earned = 3*1 + 3*0.48 + 3*0.126 + 1*0 + 1*1 = 5.818, possible = 3+3+3+1+1 = 11
    assert e.score == 52.89
    assert e.must_have_score == 53.53  # 4.818 / 9
    assert e.nice_to_have_score == 50.0  # 1 / 2
    assert "Missing must-haves" not in e.summary
    assert "Amazon Kinesis (via Apache Kafka)" in e.summary


def test_partial_credit_picks_the_strongest_neighbour(graph):
    # Cy knows Docker (edge 0.7) and Helm (edge 0.8); both neighbour Kubernetes.
    e = graph.match("j2", "c3", AS_OF)
    k8s = by_skill(e.partial)["Kubernetes"]
    assert (k8s.via, k8s.credit) == ("Helm", 0.48)  # 0.6 * 0.8, not 0.6 * 0.7
    assert [m.skill for m in e.matched] == ["Helm", "Docker"]
    assert by_skill(e.partial)["Terraform"].via == "Helm"  # 0.6 * 0.5 * 1.0
    assert by_skill(e.partial)["Terraform"].credit == 0.3


def test_recency_decays_with_time_since_last_used(graph):
    old = graph.match("j3", "c2", AS_OF)
    python = by_skill(old.matched)["Python"]
    assert python.recency == pytest.approx(0.5, abs=1e-3)  # three years is one half-life
    assert python.recency == 0.4999
    assert old.score == pytest.approx(100 * 3 * 0.4999 / 7, abs=0.01)

    fresh = graph.match("j3", "c2", date(2023, 6, 1))
    assert by_skill(fresh.matched)["Python"].recency == 1.0

    # an as-of date before last_used is clamped rather than amplified
    early = graph.match("j3", "c2", date(2020, 1, 1))
    assert by_skill(early.matched)["Python"].recency == 1.0


def test_recency_never_drops_below_the_floor(graph):
    e = graph.match("j3", "c1", AS_OF)  # Docker was last used in 2015
    assert by_skill(e.matched)["Docker"].recency == 0.3
    assert e.score == 90.0  # (3 + 3 + 0.3) / 7


def test_candidate_with_no_skills_scores_zero(graph):
    e = graph.match("j1", "c4", AS_OF)
    assert e.score == 0.0
    assert e.counts.model_dump() == {"matched": 0, "partial": 0, "missing": 5}
    assert "Missing must-haves: Amazon Kinesis, Kubernetes, Python." in e.summary


def test_skills_the_job_does_not_ask_for_earn_nothing(graph):
    # c1 also has Kafka, but j3 requires nothing Kafka is related to
    e = graph.match("j3", "c1", AS_OF)
    assert [m.skill for m in e.matched] == ["PostgreSQL", "Python", "Docker"]
    assert e.partial == [] and e.missing == []
    assert e.score == pytest.approx(100 * (3 + 3 + 0.3) / 7, abs=0.01)


def test_unknown_ids_raise(graph):
    with pytest.raises(NotFoundError):
        graph.match("nope", "c1", AS_OF)
    with pytest.raises(NotFoundError):
        graph.match("j1", "nope", AS_OF)


def test_loading_twice_changes_nothing(backend):
    from skills_graph.service import SkillsGraph

    from .fixtures import MINI

    g = SkillsGraph(backend)
    first = g.load(MINI)
    second = g.load(MINI)
    assert first == second
    assert first["skills"] == 11 and first["related_to"] == 6 and first["requires"] == 13


def test_reload_drops_requirements_a_job_no_longer_lists(backend):
    from skills_graph.service import SkillsGraph

    from .fixtures import AS_OF, MINI

    g = SkillsGraph(backend)
    g.load(MINI)
    edited = MINI.model_copy(deep=True)
    edited.jobs[0].requires = edited.jobs[0].requires[:2]
    g.load(edited)
    e = g.match("j1", "c1", AS_OF)
    assert [r.skill for r in [*e.matched, *e.partial, *e.missing]] == ["Python", "Amazon Kinesis"]
