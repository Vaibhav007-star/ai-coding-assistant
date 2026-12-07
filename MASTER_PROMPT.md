# MASTER PROMPT — AI Coding Assistant

## 0. Identity
| Field | Value |
|---|---|
| Roadmap # | 45 |
| Level | Portfolio-Level (20–40 LPA) |
| Priority | 5/5 (⭐⭐⭐⭐⭐) |
| Repo name | `ai-coding-assistant` |
| One-line pitch | AST-aware AI Coding Assistant with Python code RAG over Kaggle's Python Code Instruction dataset, live `ast` complexity & bug-risk analyzer, local Git repository inspector, and a 3D AST / Codebase Complexity Space. |

## 1. Dataset (REAL DATA ONLY)
- **Source**: Kaggle `thedevastator/python-code-instruction-dataset`
- **Fetch**: `python scripts/fetch_data.py`

## 2. Architecture
- `src/ast_analyzer.py`: Real Python `ast` parser extracting functions, classes, imports, cyclomatic complexity, max nesting depth, and lint/anti-pattern warnings.
- `src/code_rag.py`: Indexes Kaggle Python code snippets + instructions with TF-IDF + SVD + 3D complexity-semantic coordinates (`LOC × Complexity × Semantic SVD1`), plus live Git repo diff/commit inspection (`git log`, `git status`, local Python file scanning).
- `app.py`: FastAPI backend serving `/api/code/ask`, `/api/ast/analyze`, `/api/git/inspect`, `/api/metrics`, `/api/manifold`.
- **UI/UX**: Dark Code Intelligence IDE (`#06090e`) with cyan/emerald syntax accents, live Python AST & Complexity Inspector, RAG Code Search, Git Repo Inspector, and **Three.js 3D AST & Code Complexity Manifold**.
