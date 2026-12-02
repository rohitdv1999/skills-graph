from .fixtures import AS_OF


def test_gaps_order_and_learning_paths(graph):
    report = graph.gaps("j1", "c1", AS_OF)
    assert [g.skill for g in report.gaps] == ["Amazon Kinesis", "Kubernetes", "Terraform"]

    kinesis, k8s, terraform = report.gaps
    assert (kinesis.status, kinesis.path, kinesis.hops) == (
        "partial",
        ["Apache Kafka", "Amazon Kinesis"],
        1,
    )
    assert (k8s.path, k8s.hops) == (["Docker", "Kubernetes"], 1)
    assert terraform.status == "missing" and terraform.must_have is False
    assert terraform.path == ["Docker", "Kubernetes", "Helm", "Terraform"]
    assert terraform.hops == 3


def test_gap_resources_are_shortest_first(graph):
    report = graph.gaps("j1", "c1", AS_OF)
    k8s = next(g for g in report.gaps if g.skill == "Kubernetes")
    assert [(r.id, r.hours) for r in k8s.resources] == [("r2", 3), ("r1", 12)]
    kinesis = next(g for g in report.gaps if g.skill == "Amazon Kinesis")
    assert [r.title for r in kinesis.resources] == ["Kinesis Streams"]


def test_path_length_is_capped_at_four_hops(backend, graph):
    four = backend.learning_path("c1", "Ansible")
    assert four.hops == 4
    assert four.path == ["Docker", "Kubernetes", "Helm", "Terraform", "Ansible"]
    assert backend.learning_path("c1", "Linux") is None  # five hops away


def test_unreachable_target_has_no_path(backend):
    from skills_graph.service import SkillsGraph

    from .fixtures import MINI

    SkillsGraph(backend).load(MINI)
    assert backend.learning_path("c1", "Go") is None
    assert backend.learning_path("c4", "Terraform") is None  # candidate with no skills


def test_path_starts_at_the_nearest_known_skill(backend, graph):
    # c3 holds Docker and Helm; Terraform is one hop from Helm
    result = backend.learning_path("c3", "Terraform")
    assert (result.path, result.hops) == (["Helm", "Terraform"], 1)


def test_similar_jobs_rank_by_shared_required_skills(graph):
    sims = graph.similar("j1", limit=5)
    assert [s.id for s in sims] == ["j3", "j2"]
    assert sims[0].shared == ["PostgreSQL", "Python"]
    assert sims[0].similarity == 0.3333  # 2 shared / (5 + 3 - 2)
    assert sims[1].shared == ["Kubernetes", "Terraform"]
    assert sims[1].similarity == 0.2857  # 2 shared / (5 + 4 - 2)


def test_similar_jobs_limit_and_isolated_job(graph):
    assert [s.id for s in graph.similar("j1", limit=1)] == ["j3"]
    assert graph.similar("j4") == []
