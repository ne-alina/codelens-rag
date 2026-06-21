import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass
class Chunk:
    chunk_id: str
    path: str
    name: str
    chunk_type: str
    start_line: int
    end_line: int
    docstring: str
    content: str


def make_chunk_id(relative_path: str, name: str, start_line: int) -> str:
    return f"{relative_path}:{name}:{start_line}"


def is_valid_chunk_id(chunk_id: str) -> bool:
    parts = chunk_id.rsplit(":", 2)
    if len(parts) != 3:
        return False
    path, name, line = parts
    if not path or "\\" in path or not name:
        return False
    return line.isdigit()


def _iter_top_level_nodes(tree: ast.AST) -> Iterator[ast.AST]:
    for node in getattr(tree, "body", []):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node


def _node_text(lines: list[str], start_line: int, end_line: int) -> str:
    start_idx = max(start_line - 1, 0)
    end_idx = max(end_line, start_line)
    return "\n".join(lines[start_idx:end_idx]).strip()


def _build_chunk(
    node: ast.AST,
    relative_path: str,
    name: str,
    chunk_type: str,
    lines: list[str],
) -> Chunk | None:
    start_line = getattr(node, "lineno", None)
    end_line = getattr(node, "end_lineno", None)
    if start_line is None or end_line is None:
        return None

    chunk_id = make_chunk_id(relative_path, name, start_line)
    if not is_valid_chunk_id(chunk_id):
        return None

    docstring = ast.get_docstring(node) if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) else ""
    content = _node_text(lines, start_line, end_line)
    return Chunk(
        chunk_id=chunk_id,
        path=relative_path,
        name=name,
        chunk_type=chunk_type,
        start_line=start_line,
        end_line=end_line,
        docstring=docstring or "",
        content=content,
    )


def extract_chunks_from_file(py_file: Path, repo_root: Path) -> list[Chunk]:
    relative_path = py_file.relative_to(repo_root).as_posix()
    source = py_file.read_text(encoding="utf-8", errors="replace")
    lines = source.splitlines()

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    chunks: list[Chunk] = []
    seen_ids: set[str] = set()

    for node in _iter_top_level_nodes(tree):
        if isinstance(node, ast.ClassDef):
            class_chunk = _build_chunk(node, relative_path, node.name, "class", lines)
            if class_chunk and class_chunk.chunk_id not in seen_ids:
                chunks.append(class_chunk)
                seen_ids.add(class_chunk.chunk_id)

            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    method_name = f"{node.name}.{item.name}"
                    method_chunk = _build_chunk(item, relative_path, method_name, "method", lines)
                    if method_chunk and method_chunk.chunk_id not in seen_ids:
                        chunks.append(method_chunk)
                        seen_ids.add(method_chunk.chunk_id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_chunk = _build_chunk(node, relative_path, node.name, "function", lines)
            if func_chunk and func_chunk.chunk_id not in seen_ids:
                chunks.append(func_chunk)
                seen_ids.add(func_chunk.chunk_id)

    return chunks


def extract_chunks(repo_root: Path) -> list[Chunk]:
    source_root = repo_root / "gymhero"
    chunks: list[Chunk] = []
    for py_file in sorted(source_root.rglob("*.py")):
        chunks.extend(extract_chunks_from_file(py_file, repo_root))
    return chunks
