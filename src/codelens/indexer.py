from dataclasses import asdict
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from .chunker import Chunk, extract_chunks
from .config import CHROMA_COLLECTION, CHROMA_DIR, EMBEDDING_MODEL


def chunk_to_document(chunk: Chunk) -> str:
    return (
        f"path: {chunk.path}\n"
        f"name: {chunk.name}\n"
        f"type: {chunk.chunk_type}\n"
        f"docstring: {chunk.docstring}\n\n"
        f"{chunk.content}"
    )


def build_index(
    repo_root: Path,
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = CHROMA_COLLECTION,
    model_name: str = EMBEDDING_MODEL,
    batch_size: int = 32,
    reset: bool = True,
) -> dict[str, int]:
    chunks = extract_chunks(repo_root)
    if not chunks:
        raise RuntimeError(f"No chunks extracted from {repo_root}")

    chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_dir))

    if reset:
        try:
            client.delete_collection(collection_name)
        except Exception:
            pass

    collection = client.get_or_create_collection(name=collection_name)

    model = SentenceTransformer(model_name)
    documents = [chunk_to_document(c) for c in chunks]
    embeddings = model.encode(documents, batch_size=batch_size, show_progress_bar=True)

    for i in range(0, len(chunks), batch_size):
        subset = chunks[i : i + batch_size]
        subset_embeddings = embeddings[i : i + batch_size]
        collection.add(
            ids=[c.chunk_id for c in subset],
            embeddings=[e.tolist() for e in subset_embeddings],
            documents=[chunk_to_document(c) for c in subset],
            metadatas=[asdict(c) for c in subset],
        )

    py_files = len(list((repo_root / "gymhero").rglob("*.py")))
    return {
        "files_processed": py_files,
        "chunks_saved": len(chunks),
        "chunks_skipped": 0,
    }
