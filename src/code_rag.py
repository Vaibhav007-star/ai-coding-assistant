"""Build Code RAG index over Kaggle Python Code Instructions + Git repo inspector."""

from __future__ import annotations

import json
import pickle
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

from src.ast_analyzer import analyze_python_code, strip_markdown_fences


def build_code_index(project_root: Path) -> dict[str, Any]:
    raw_csv = project_root / "data" / "raw" / "code" / "train.csv"
    proc_dir = project_root / "data" / "processed"
    proc_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(raw_csv).dropna(subset=["instruction", "output"]).copy()
    df["instruction"] = df["instruction"].astype(str).str.strip()
    df["output"] = df["output"].astype(str).map(strip_markdown_fences)
    df = df.drop_duplicates(subset=["instruction"]).reset_index(drop=True)

    corpus_items: list[dict[str, Any]] = []
    texts: list[str] = []
    import_counts = Counter()
    valid_count = 0
    complexities = []
    locs = []

    for idx, row in enumerate(df.itertuples(index=False)):
        ast_info = analyze_python_code(row.output)
        if ast_info["syntax_valid"]:
            valid_count += 1
        for imp in ast_info["imports"]:
            import_counts[imp] += 1
        complexities.append(ast_info["complexity"])
        locs.append(ast_info["loc"])

        texts.append(f"{row.instruction}\n{row.output[:1200]}")
        corpus_items.append(
            {
                "id": idx,
                "instruction": row.instruction,
                "code": row.output,
                "loc": ast_info["loc"],
                "complexity": ast_info["complexity"],
                "syntax_valid": ast_info["syntax_valid"],
                "imports": ast_info["imports"],
                "functions": [f["name"] for f in ast_info["functions"]],
                "warnings": ast_info["warnings"],
            }
        )

    vec = TfidfVectorizer(max_features=18000, ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    tfidf = vec.fit_transform(texts)
    svd = TruncatedSVD(n_components=40, random_state=42)
    dense = normalize(svd.fit_transform(tfidf), norm="l2").astype(np.float32)

    # 3D coordinates: (LOC, Complexity, Semantic SVD1)
    max_loc = max(np.percentile(locs, 95), 1)
    max_comp = max(np.percentile(complexities, 95), 1)
    for idx, item in enumerate(corpus_items):
        x = (min(item["loc"], max_loc) / max_loc - 0.5) * 4.8
        y = (min(item["complexity"], max_comp) / max_comp - 0.5) * 4.2
        z = float(np.clip(dense[idx, 0] * 6.0, -2.5, 2.5))
        item["xyz"] = [round(x, 4), round(y, 4), round(z, 4)]

    sparse.save_npz(proc_dir / "tfidf_matrix.npz", tfidf)
    np.save(proc_dir / "dense_svd.npy", dense)
    with (proc_dir / "models.pkl").open("wb") as f:
        pickle.dump({"vectorizer": vec, "svd": svd}, f)

    (proc_dir / "code_corpus.json").write_text(
        json.dumps(corpus_items, ensure_ascii=False), encoding="utf-8"
    )

    step = max(1, len(corpus_items) // 1800)
    manifold = [
        {"id": c["id"], "instruction": c["instruction"][:80], "complexity": c["complexity"], "syntax_valid": c["syntax_valid"], "xyz": c["xyz"]}
        for c in corpus_items[::step][:1800]
    ]
    (proc_dir / "manifold_sample.json").write_text(
        json.dumps(manifold, ensure_ascii=False), encoding="utf-8"
    )

    metrics = {
        "total_snippets": len(corpus_items),
        "ast_valid_count": valid_count,
        "ast_valid_rate": round(valid_count / max(len(corpus_items), 1), 4),
        "median_loc": int(np.median(locs)),
        "median_complexity": int(np.median(complexities)),
        "top_imports": [{"name": k, "count": v} for k, v in import_counts.most_common(10)],
    }
    (proc_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return metrics


class CodeAssistant:
    """Code RAG + AST Review + Local Git Inspector."""

    def __init__(self, proc_dir: Path, project_root: Path) -> None:
        self.project_root = project_root
        self.tfidf = sparse.load_npz(proc_dir / "tfidf_matrix.npz")
        self.dense = np.load(proc_dir / "dense_svd.npy")
        with (proc_dir / "models.pkl").open("rb") as f:
            b = pickle.load(f)
        self.vec = b["vectorizer"]
        self.svd = b["svd"]
        self.corpus: list[dict[str, Any]] = json.loads(
            (proc_dir / "code_corpus.json").read_text(encoding="utf-8")
        )

    def search_code(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        q_tfidf = self.vec.transform([query])
        q_dense = normalize(self.svd.transform(q_tfidf), norm="l2").astype(np.float32)
        lex = cosine_similarity(q_tfidf, self.tfidf).ravel()
        sem = (self.dense @ q_dense.T).ravel()
        score = 0.65 * lex + 0.35 * sem
        top_idx = np.argpartition(score, -top_k)[-top_k:]
        top_idx = top_idx[np.argsort(score[top_idx])[::-1]]
        return [{**self.corpus[int(i)], "score": round(float(score[int(i)]), 4)} for i in top_idx]

    def inspect_git_repo(self) -> dict[str, Any]:
        try:
            log_out = subprocess.check_output(
                ["git", "log", "-n", "8", "--pretty=format:%h|%an|%s"],
                cwd=str(self.project_root),
                text=True,
                stderr=subprocess.DEVNULL,
            )
            commits = [
                {"hash": p[0], "author": p[1], "message": p[2]}
                for line in log_out.splitlines()
                if len(p := line.split("|", 2)) == 3
            ]
        except Exception:
            commits = []

        py_files = [
            str(p.relative_to(self.project_root))
            for p in sorted(self.project_root.rglob("*.py"))
            if ".venv" not in p.parts and "__pycache__" not in p.parts
        ]
        return {"commits": commits, "python_files": py_files[:20]}


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    print(json.dumps(build_code_index(root), indent=2))
