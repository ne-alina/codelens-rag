import json
from pathlib import Path

from src.codelens.config import QUESTIONS_PATH, TOP_K
from src.codelens.search import CodeSearch


def evaluate(questions_path: Path = QUESTIONS_PATH, output_path: Path = Path("results.json")) -> Path:
    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    searcher = CodeSearch()
    results: list[dict] = []

    for item in questions:
        found = searcher.search(item["query"], top_k=TOP_K)
        chunk_ids = [row["chunk_id"] for row in found][:TOP_K]

        if len(chunk_ids) < TOP_K:
            chunk_ids.extend([""] * (TOP_K - len(chunk_ids)))

        results.append({"question_id": item["question_id"], "top_5_chunks": chunk_ids})

    output_path.write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return output_path


def main() -> int:
    output = evaluate()
    print(f"Saved evaluation output to: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
