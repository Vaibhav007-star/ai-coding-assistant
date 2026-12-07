"""Python AST parser, complexity scorer, anti-pattern detector, and 3D AST graph builder."""

from __future__ import annotations

import ast
import re
from typing import Any

BRANCH_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.IfExp)


def strip_markdown_fences(code: str) -> str:
    """Remove ```python ... ``` wrappers if present."""
    s = code.strip()
    m = re.match(r"^```(?:python|py)?\s*\n(.*?)```$", s, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else s


def _max_depth(node: ast.AST, depth: int = 0) -> int:
    children = list(ast.iter_child_nodes(node))
    if not children:
        return depth
    return max(_max_depth(c, depth + 1) for c in children)


def analyze_python_code(raw_code: str) -> dict[str, Any]:
    """Parse Python code via ast and return structural metrics, warnings, and AST graph."""
    code = strip_markdown_fences(raw_code)
    lines = [ln for ln in code.splitlines() if ln.strip()]
    loc = len(lines)

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return {
            "syntax_valid": False,
            "error": f"Line {exc.lineno}: {exc.msg}",
            "loc": loc,
            "complexity": 1,
            "max_depth": 0,
            "functions": [],
            "classes": [],
            "imports": [],
            "warnings": [f"SyntaxError at line {exc.lineno}: {exc.msg}"],
            "ast_nodes": [],
            "ast_edges": [],
        }

    functions: list[dict[str, Any]] = []
    classes: list[str] = []
    imports: list[str] = []
    warnings: list[str] = []
    complexity = 1

    ast_nodes: list[dict[str, Any]] = []
    ast_edges: list[list[int]] = []

    def walk_graph(node: ast.AST, parent_idx: int | None, level: int) -> None:
        if len(ast_nodes) >= 120:
            return
        idx = len(ast_nodes)
        label = type(node).__name__
        if isinstance(node, ast.FunctionDef):
            label = f"def {node.name}()"
        elif isinstance(node, ast.ClassDef):
            label = f"class {node.name}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            label = f"call {node.func.id}()"
        ast_nodes.append({"id": idx, "type": type(node).__name__, "label": label, "depth": level})
        if parent_idx is not None:
            ast_edges.append([parent_idx, idx])
        for child in ast.iter_child_nodes(node):
            walk_graph(child, idx, level + 1)

    walk_graph(tree, None, 0)

    for node in ast.walk(tree):
        if isinstance(node, BRANCH_NODES):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += max(0, len(node.values) - 1)

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn_comp = 1 + sum(1 for sub in ast.walk(node) if isinstance(sub, BRANCH_NODES))
            functions.append(
                {
                    "name": node.name,
                    "args": [a.arg for a in node.args.args],
                    "lineno": node.lineno,
                    "complexity": fn_comp,
                }
            )
            for default in node.args.defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    warnings.append(f"Line {node.lineno}: Mutable default argument in `{node.name}()`")

        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)

        elif isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name.split(".")[0])

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.append(node.module.split(".")[0])
            if any(a.name == "*" for a in node.names):
                warnings.append(f"Line {node.lineno}: Wildcard `import *` reduces namespace clarity")

        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            warnings.append(f"Line {node.lineno}: Bare `except:` catches SystemExit/KeyboardInterrupt")

        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
            warnings.append(f"Line {node.lineno}: Dynamic `{node.func.id}()` call poses code-injection risk")

    return {
        "syntax_valid": True,
        "error": None,
        "loc": loc,
        "complexity": complexity,
        "max_depth": _max_depth(tree),
        "functions": functions,
        "classes": classes,
        "imports": sorted(set(imports)),
        "warnings": warnings,
        "ast_nodes": ast_nodes,
        "ast_edges": ast_edges,
    }
