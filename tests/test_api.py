def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_match_endpoint(client):
    r = client.get("/jobs/j1/match/c1", params={"as_of": "2026-06-01"})
    assert r.status_code == 200
    body = r.json()
    assert body["score"] == 52.89
    assert body["counts"] == {"matched": 2, "partial": 2, "missing": 1}
    assert body["partial"][0]["skill"] == "Amazon Kinesis"
    assert body["partial"][0]["via"] == "Apache Kafka"
    assert body["as_of"] == "2026-06-01"


def test_gaps_endpoint(client):
    r = client.get("/candidates/c1/gaps", params={"job": "j1", "as_of": "2026-06-01"})
    assert r.status_code == 200
    gaps = r.json()["gaps"]
    assert [g["skill"] for g in gaps] == ["Amazon Kinesis", "Kubernetes", "Terraform"]
    assert gaps[2]["path"] == ["Docker", "Kubernetes", "Helm", "Terraform"]
    assert gaps[1]["resources"][0]["id"] == "r2"


def test_similar_endpoint(client):
    r = client.get("/jobs/j1/similar", params={"limit": 1})
    assert r.status_code == 200
    assert [s["id"] for s in r.json()] == ["j3"]


def test_extract_endpoint(client):
    r = client.post("/extract", json={"text": "Python and k8s required. No Go needed."})
    assert r.status_code == 200
    body = r.json()
    assert [s["skill"] for s in body["skills"]] == ["Python", "Kubernetes"]
    assert [n["skill"] for n in body["negated"]] == ["Go"]


def test_not_found_and_validation_errors(client):
    assert client.get("/jobs/nope/match/c1").status_code == 404
    assert client.get("/jobs/j1/match/nope").status_code == 404
    assert client.get("/jobs/nope/similar").status_code == 404
    assert client.get("/candidates/c1/gaps").status_code == 422  # job is required
    assert client.get("/jobs/j1/match/c1", params={"as_of": "yesterday"}).status_code == 422
    assert client.get("/jobs/j1/similar", params={"limit": 0}).status_code == 422


def test_load_is_idempotent(client):
    first = client.post("/load").json()  # no body: the bundled seed
    second = client.post("/load").json()
    assert first == second
    assert first["skills"] >= 120 and first["jobs"] >= 20
