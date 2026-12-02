"""A tiny hand-checkable dataset. Expected scores in the tests are worked out from it by hand."""

from datetime import date

from skills_graph.models import Dataset

AS_OF = date(2026, 6, 1)

MINI = Dataset.model_validate(
    {
        "families": ["Backend", "Data", "Cloud", "DevOps"],
        "skills": [
            {"name": "Python", "family": "Backend", "aliases": ["Python3"]},
            {"name": "Go", "family": "Backend", "aliases": ["Golang"], "case_sensitive": ["Go"]},
            {"name": "PostgreSQL", "family": "Data", "aliases": ["Postgres"]},
            {"name": "Apache Kafka", "family": "Data", "aliases": ["Kafka"]},
            {"name": "Amazon Kinesis", "family": "Cloud", "aliases": ["Kinesis"]},
            {"name": "Docker", "family": "DevOps", "aliases": ["containers"]},
            {"name": "Kubernetes", "family": "DevOps", "aliases": ["k8s"]},
            {"name": "Helm", "family": "DevOps"},
            {"name": "Terraform", "family": "DevOps"},
            {"name": "Ansible", "family": "DevOps"},
            {"name": "Linux", "family": "DevOps"},
        ],
        "related": [
            {"a": "Apache Kafka", "b": "Amazon Kinesis", "weight": 0.8},
            {"a": "Docker", "b": "Kubernetes", "weight": 0.7},
            {"a": "Kubernetes", "b": "Helm", "weight": 0.8},
            {"a": "Helm", "b": "Terraform", "weight": 0.5},
            {"a": "Terraform", "b": "Ansible", "weight": 0.5},
            {"a": "Ansible", "b": "Linux", "weight": 0.5},
        ],
        "jobs": [
            {
                "id": "j1",
                "title": "Streaming Engineer",
                "company": "Acme Streams",
                "requires": [
                    {"skill": "Python", "level": 3, "must_have": True},
                    {"skill": "Amazon Kinesis", "level": 3, "must_have": True},
                    {"skill": "Kubernetes", "level": 2, "must_have": True},
                    {"skill": "Terraform", "level": 2, "must_have": False},
                    {"skill": "PostgreSQL", "level": 2, "must_have": False},
                ],
            },
            {
                "id": "j2",
                "title": "Platform Engineer",
                "company": "Acme Streams",
                "requires": [
                    {"skill": "Kubernetes", "level": 4, "must_have": True},
                    {"skill": "Helm", "level": 3, "must_have": True},
                    {"skill": "Terraform", "level": 3, "must_have": True},
                    {"skill": "Docker", "level": 2, "must_have": False},
                ],
            },
            {
                "id": "j3",
                "title": "Backend Engineer",
                "company": "Bluebird Apps",
                "requires": [
                    {"skill": "Python", "level": 3, "must_have": True},
                    {"skill": "PostgreSQL", "level": 3, "must_have": True},
                    {"skill": "Docker", "level": 2, "must_have": False},
                ],
            },
            {
                "id": "j4",
                "title": "Go Developer",
                "company": "Bluebird Apps",
                "requires": [{"skill": "Go", "level": 3, "must_have": True}],
            },
        ],
        "candidates": [
            {
                "id": "c1",
                "name": "Ada Example",
                "skills": [
                    {"skill": "Python", "years": 6, "last_used": "2026-06-01"},
                    {"skill": "Apache Kafka", "years": 4, "last_used": "2026-06-01"},
                    {"skill": "Docker", "years": 5, "last_used": "2015-01-01"},
                    {"skill": "PostgreSQL", "years": 3, "last_used": "2026-06-01"},
                ],
            },
            {
                "id": "c2",
                "name": "Ben Stale",
                "skills": [{"skill": "Python", "years": 5, "last_used": "2023-06-01"}],
            },
            {
                "id": "c3",
                "name": "Cy Both",
                "skills": [
                    {"skill": "Docker", "years": 5, "last_used": "2026-06-01"},
                    {"skill": "Helm", "years": 2, "last_used": "2026-06-01"},
                ],
            },
            {"id": "c4", "name": "Dee Empty", "skills": []},
        ],
        "resources": [
            {
                "id": "r1",
                "title": "Kubernetes Long Course",
                "kind": "course",
                "hours": 12,
                "teaches": ["Kubernetes", "Helm"],
            },
            {
                "id": "r2",
                "title": "Kubernetes Quickstart",
                "kind": "tutorial",
                "hours": 3,
                "teaches": ["Kubernetes"],
            },
            {
                "id": "r3",
                "title": "Terraform Basics",
                "kind": "course",
                "hours": 8,
                "teaches": ["Terraform"],
            },
            {
                "id": "r4",
                "title": "Kinesis Streams",
                "kind": "course",
                "hours": 6,
                "teaches": ["Amazon Kinesis"],
            },
        ],
    }
)
