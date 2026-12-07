"""Tests for AI Coding Assistant AST analyzer and Code RAG API."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app import app
from src.ast_analyzer import analyze_python_code


def test_ast_analyzer_catches_antipatterns() -> None:
    sample = "def bad(x=[]):\n    try:\n        return eval('1+1')\n    except:\n        return x\n"
    res = analyze_python_code(sample)
    assert res["syntax_valid"] is True
    assert res["complexity"] >= 2
    assert len(res["warnings"]) == 3


def test_api_endpoints() -> None:
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200

    ast_res = client.post("/api/ast/analyze", json={"code": "def add(a, b):\n    return a + b"})
    assert ast_res.status_code == 200
    assert ast_res.json()["functions"][0]["name"] == "add"

    proc_dir = Path(__file__).resolve().parents[1] / "data" / "processed"
    if (proc_dir / "tfidf_matrix.npz").exists():
        m = client.get("/api/metrics")
        assert m.status_code == 200
        assert m.json()["total_snippets"] > 10000

        q = client.post("/api/code/ask", json={"query": "sort list", "top_k": 3})
        assert q.status_code == 200
        assert len(q.json()["results"]) == 3
