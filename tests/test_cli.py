import json

from skills_graph.cli import main


def run(capsys, *argv):
    code = main(list(argv))
    return code, capsys.readouterr()


def test_seed_lists_ids(capsys):
    code, out = run(capsys, "seed")
    ids = json.loads(out.out)
    assert code == 0
    assert "job-001" in [j["id"] for j in ids["jobs"]]
    assert len(ids["candidates"]) == 5


def test_load_prints_counts(capsys):
    code, out = run(capsys, "load")
    assert code == 0
    assert json.loads(out.out)["skills"] == 120


def test_match_prints_the_explanation(capsys):
    code, out = run(capsys, "match", "job-001", "cand-001", "--as-of", "2026-06-01")
    body = json.loads(out.out)
    assert code == 0
    assert body["job"]["id"] == "job-001"
    assert any(
        p["skill"] == "Amazon Kinesis" and p["via"] == "Apache Kafka" for p in body["partial"]
    )


def test_gaps_and_similar(capsys):
    code, out = run(capsys, "gaps", "cand-005", "--job", "job-003", "--as-of", "2026-06-01")
    assert code == 0 and json.loads(out.out)["gaps"]

    code, out = run(capsys, "similar", "job-001", "--limit", "2")
    assert code == 0 and len(json.loads(out.out)) == 2


def test_extract_reads_text_argument(capsys):
    code, out = run(capsys, "extract", "Python and k8s. No Java required.")
    body = json.loads(out.out)
    assert code == 0
    assert [s["skill"] for s in body["skills"]] == ["Python", "Kubernetes"]
    assert [n["skill"] for n in body["negated"]] == ["Java"]


def test_unknown_job_is_a_clean_error(capsys):
    code, out = run(capsys, "match", "job-999", "cand-001")
    assert code == 1
    assert "not found" in out.err
