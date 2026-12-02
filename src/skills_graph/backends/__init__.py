"""Backends: Neo4j (Cypher) and an in-memory twin."""

from __future__ import annotations

import os

from .base import Backend
from .memory import MemoryBackend
from .neo4j_backend import Neo4jBackend


def backend_from_env() -> Backend:
    """Neo4j when NEO4J_URI is set, otherwise the in-memory backend.

    Credentials come from NEO4J_USER / NEO4J_PASSWORD; NEO4J_DATABASE is optional.
    """
    uri = os.environ.get("NEO4J_URI")
    if not uri:
        return MemoryBackend()
    auth = (os.environ.get("NEO4J_USER", "neo4j"), os.environ.get("NEO4J_PASSWORD", ""))
    return Neo4jBackend(uri, auth=auth, database=os.environ.get("NEO4J_DATABASE"))


__all__ = ["Backend", "MemoryBackend", "Neo4jBackend", "backend_from_env"]
