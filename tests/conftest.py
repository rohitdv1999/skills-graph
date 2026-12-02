import os

import pytest
from fastapi.testclient import TestClient

from skills_graph.api import create_app
from skills_graph.backends import MemoryBackend, Neo4jBackend
from skills_graph.service import SkillsGraph

from .fixtures import MINI

OUR_LABELS = ["Skill", "SkillFamily", "Job", "Candidate", "Resource"]


def _neo4j_backend() -> Neo4jBackend:
    uri = os.environ.get("NEO4J_URI")
    if not uri:
        if os.environ.get("REQUIRE_NEO4J"):
            pytest.fail("REQUIRE_NEO4J is set but NEO4J_URI is not")
        pytest.skip("NEO4J_URI not set")
    auth = (os.environ.get("NEO4J_USER", "neo4j"), os.environ.get("NEO4J_PASSWORD", ""))
    backend = Neo4jBackend(uri, auth=auth, database=os.environ.get("NEO4J_DATABASE"))
    backend.ensure_schema()
    # Only nodes carrying this project's labels are removed.
    backend._driver.execute_query(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l IN $labels) DETACH DELETE n",
        labels=OUR_LABELS,
        database_=backend._database,
    )
    return backend


@pytest.fixture(params=["memory", pytest.param("neo4j", marks=pytest.mark.neo4j)])
def backend(request):
    b = MemoryBackend() if request.param == "memory" else _neo4j_backend()
    yield b
    b.close()


@pytest.fixture
def graph(backend):
    g = SkillsGraph(backend)
    g.load(MINI)
    return g


@pytest.fixture
def client(backend):
    app = create_app(backend, autoload=False)
    with TestClient(app) as c:
        assert c.post("/load", json=MINI.model_dump(mode="json")).status_code == 200
        yield c
