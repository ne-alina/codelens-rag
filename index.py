import argparse
from pathlib import Path

from src.codelens.config import DEFAULT_REPO_ROOT
from src.codelens.indexer import build_index


def main() -> int:
    parser = argparse.ArgumentParser(description="Build vector index for CodeLens RAG.")
    parser.add_argument(
        "repo_path",
        nargs="?",
        default=str(DEFAULT_REPO_ROOT),
        help="Path to extracted gymhero repository root",
    )
    parser.add_argument(
        "--no-reset",
        action="store_true",
        help="Do not drop existing collection before indexing",
    )
    args = parser.parse_args()

    repo_root = Path(args.repo_path).resolve()
    if not (repo_root / "gymhero").exists():
        raise SystemExit(f"Invalid repo root: {repo_root}. Expected nested folder 'gymhero/'.")

    summary = build_index(repo_root=repo_root, reset=not args.no_reset)
    print("Indexing complete")
    print(f"Files processed: {summary['files_processed']}")
    print(f"Chunks saved: {summary['chunks_saved']}")
    print(f"Chunks skipped: {summary['chunks_skipped']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
