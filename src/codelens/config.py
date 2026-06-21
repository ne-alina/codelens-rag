from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = PROJECT_ROOT / "dataset_case3_v1.0_fix"
DEFAULT_REPO_ROOT = DATASET_DIR / "codebase_python" / "gymhero"
QUESTIONS_PATH = DATASET_DIR / "eval_questions.json"

CHROMA_DIR = PROJECT_ROOT / "storage" / "chroma"
CHROMA_COLLECTION = "gymhero_chunks"

EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
TOP_K = 5
