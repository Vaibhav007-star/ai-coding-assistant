# AI Coding Assistant

> Roadmap #45 (Portfolio-Level 20–40 LPA, Priority 5/5) — AST-aware AI Coding Assistant indexing **18,576 real Python snippets** from Kaggle (`thedevastator/python-code-instruction-dataset`), with live Python `ast` complexity & anti-pattern analysis, local Git repository inspection, and a dual-mode **Three.js 3D AST Tree & Complexity Manifold**.

## Quickstart
```bash
pip install -r requirements.txt
python scripts/fetch_data.py
python -m src.code_rag
uvicorn app:app --host 127.0.0.1 --port 8005
```

## Run Tests
```bash
python -m pytest -v
```
