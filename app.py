"""FastAPI backend for AI Coding Assistant."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.ast_analyzer import analyze_python_code
from src.code_rag import CodeAssistant

PROJECT_ROOT = Path(__file__).resolve().parent
PROC_DIR = PROJECT_ROOT / "data" / "processed"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
STATIC_DIR = PROJECT_ROOT / "static"

app = FastAPI(title="AI Coding Assistant", version="1.0.0")
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_ASSISTANT: CodeAssistant | None = None


def get_assistant() -> CodeAssistant:
    global _ASSISTANT
    if _ASSISTANT is None:
        if not (PROC_DIR / "tfidf_matrix.npz").exists():
            raise HTTPException(status_code=503, detail="Code index not built yet.")
        _ASSISTANT = CodeAssistant(PROC_DIR, PROJECT_ROOT)
    return _ASSISTANT


class CodeSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(5, ge=1, le=12)


class AstAnalyzeRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=30000)


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((TEMPLATES_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/metrics")
def get_metrics() -> Any:
    return json.loads((PROC_DIR / "metrics.json").read_text(encoding="utf-8"))


@app.get("/api/manifold")
def get_manifold() -> Any:
    return json.loads((PROC_DIR / "manifold_sample.json").read_text(encoding="utf-8"))


@app.get("/api/git/inspect")
def inspect_git() -> dict[str, Any]:
    return get_assistant().inspect_git_repo()


@app.post("/api/code/ask")
def ask_code(req: CodeSearchRequest) -> dict[str, Any]:
    hits = get_assistant().search_code(req.query, top_k=req.top_k)
    return {"query": req.query, "results": hits}


@app.post("/api/ast/analyze")
def analyze_ast(req: AstAnalyzeRequest) -> dict[str, Any]:
    return analyze_python_code(req.code)
