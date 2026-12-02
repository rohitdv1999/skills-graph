"""Static checks on the Cypher files; these run without a database."""

import re
from importlib import resources

from skills_graph.backends.neo4j_backend import cypher, statements


def _params(name: str) -> set[str]:
    body = "\n".join(
        line for line in cypher(name).splitlines() if not line.lstrip().startswith("//")
    )
    return set(re.findall(r"\$(\w+)", body))


def test_match_query_takes_exactly_the_parameters_the_backend_passes():
    assert _params("match") == {
        "job_id",
        "candidate_id",
        "as_of",
        "half_life",
        "floor",
        "partial_cap",
    }


def test_other_queries_parameters():
    assert _params("learning_path") == {"candidate_id", "target"}
    assert _params("similar_jobs") == {"job_id", "limit"}
    assert _params("resources_for") == {"skill"}
    for name in ("load_taxonomy", "load_related", "load_jobs", "load_requires", "load_has"):
        assert _params(name) == {"rows"}


def test_schema_is_a_list_of_idempotent_statements():
    stmts = statements("schema")
    assert len(stmts) == 7
    assert all("IF NOT EXISTS" in s for s in stmts)


def test_only_the_schema_file_holds_several_statements():
    for f in resources.files("skills_graph.cypher").iterdir():
        if f.name.endswith(".cypher") and f.name != "schema.cypher":
            assert len(statements(f.name.removesuffix(".cypher"))) == 1, f.name
