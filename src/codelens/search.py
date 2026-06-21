from pathlib import Path
import re

import chromadb
from sentence_transformers import SentenceTransformer

from .config import CHROMA_COLLECTION, CHROMA_DIR, EMBEDDING_MODEL, TOP_K


class CodeSearch:
    def __init__(
        self,
        chroma_dir: Path = CHROMA_DIR,
        collection_name: str = CHROMA_COLLECTION,
        model_name: str = EMBEDDING_MODEL,
    ) -> None:
        self.client = chromadb.PersistentClient(path=str(chroma_dir))
        self.collection = self.client.get_collection(collection_name)
        self.model = SentenceTransformer(model_name)

    @staticmethod
    def expand_query(query: str) -> str:
        q = query.lower()
        extras = []
        if any(token in q for token in ["pagination", "пагинац", "page", "limit", "offset"]):
            extras.extend(["get_pagination_params", "CRUDRepository.get_many", "limit", "offset", "page"])
        if any(token in q for token in ["session", "db", "database", "бд", "сесс"]):
            extras.extend(["get_db", "get_local_session", "session", "database"])
        if any(token in q for token in ["owner", "superuser", "суперпольз", "delete", "удал"]):
            extras.extend(
                [
                    "delete_training_plan",
                    "get_current_active_user",
                    "is_super_user",
                    "owner_id",
                ]
            )
        if any(token in q for token in ["jwt", "token", "токен", "auth", "авториз", "credential"]):
            extras.extend(
                [
                    "create_access_token",
                    "get_token",
                    "get_current_user",
                    "_get_credential_exception",
                    "ACCESS_TOKEN_EXPIRE_MINUTES",
                ]
            )
        if any(token in q for token in ["register", "account", "email", "taken", "exists", "регистр", "аккаунт"]):
            extras.extend(
                [
                    "register",
                    "get_user_by_email",
                    "HTTP_409_CONFLICT",
                    "already exists",
                    "UserRegister",
                ]
            )
        if any(token in q for token in ["config", "settings", "environment", "runtime", "env", "окружен"]):
            extras.extend(
                [
                    "get_settings",
                    "Settings",
                    "LocalDevSettings",
                    "ContainerDevSettings",
                    "env_file",
                    "BaseSettings",
                ]
            )
        if any(token in q for token in ["postgresql", "postgres", "подключ", "connection url", "database url", "sqlalchemy"]):
            extras.extend(
                [
                    "build_sqlalchemy_database_url_from_settings",
                    "POSTGRES",
                    "database url",
                ]
            )
        if any(token in q for token in ["superuser", "суперпольз"]):
            extras.extend(["get_current_superuser", "is_super_user"])

        normalized = re.sub(r"\s+", " ", query).strip()
        if not extras:
            return normalized
        return f"{normalized} {' '.join(dict.fromkeys(extras))}"

    @staticmethod
    def _lexical_score(query: str, metadata: dict, content: str) -> int:
        q_tokens = set(re.findall(r"[a-zA-Zа-яА-Я_]{3,}", query.lower()))
        combined = " ".join(
            [
                str(metadata.get("name", "")),
                str(metadata.get("path", "")),
                str(metadata.get("docstring", "")),
                content.lower(),
            ]
        )
        c_tokens = set(re.findall(r"[a-zA-Zа-яА-Я_]{3,}", combined))
        return len(q_tokens.intersection(c_tokens))

    @staticmethod
    def _heuristic_boost(query: str, metadata: dict) -> float:
        q = query.lower()
        name = str(metadata.get("name", "")).lower()
        path = str(metadata.get("path", "")).lower()
        chunk_type = str(metadata.get("chunk_type", "")).lower()
        boost = 0.0

        if any(token in q for token in ["pagination", "пагинац", "limit", "offset"]):
            if "get_pagination_params" in name:
                boost += 1.5
            if "get_many" in name:
                boost += 1.0
        if any(token in q for token in ["session", "database", "db", "сесс", "бд"]):
            if "get_db" in name or "get_local_session" in name:
                boost += 1.2
            if "/database/" in path:
                boost += 0.6
        if any(token in q for token in ["superuser", "суперпольз"]):
            if "is_super_user" in name:
                boost += 1.5
            if "get_current_superuser" in name:
                boost += 1.6
        if any(token in q for token in ["owner", "владел", "delete", "удал"]):
            if "get_current_active_user" in name:
                boost += 1.3
            if "delete_training_plan" in name:
                boost += 1.1
        if any(token in q for token in ["register", "account", "email", "taken", "exists"]):
            if name == "register" and "/auth.py" in path:
                boost += 2.0
            if "get_user_by_email" in name:
                boost += 1.8
            if "create_user" in name and "/user.py" in path:
                boost -= 0.8
        if any(token in q for token in ["config", "settings", "environment", "runtime", "env", "окружен"]):
            if "/config.py" in path:
                boost += 0.8
            if name == "settings":
                boost += 1.4
            if name == "localdevsettings":
                boost += 1.6
            if name == "get_settings":
                boost += 1.2
        if any(token in q for token in ["postgresql", "postgres", "подключ", "connection", "database url"]):
            if "build_sqlalchemy_database_url_from_settings" in name:
                boost += 2.5
            if "/database/session.py" in path:
                boost += 0.8
            if name == "settings" and chunk_type == "class":
                boost -= 0.5
        if any(token in q for token in ["token", "токен"]) and any(
            token in q for token in ["expire", "жизн", "срок", "lifetime", "minutes"]
        ):
            if "create_access_token" in name:
                boost += 1.2
            if name == "settings" and chunk_type == "class":
                boost += 2.0
        elif any(token in q for token in ["token", "токен", "expire", "жизн", "срок"]):
            if "create_access_token" in name:
                boost += 1.0
            if name == "settings" and chunk_type == "class":
                boost += 1.3
        if any(token in q for token in ["credential", "validate", "jwt"]):
            if "_get_credential_exception" in name:
                boost += 1.8
            if "get_token" in name:
                boost += 0.8
        if any(token in q for token in ["уникальн", "unique", "duplicate"]) and any(
            token in q for token in ["план", "plan"]
        ):
            if "get_one" in name:
                boost += 2.0
            if "create_training_plan" in name:
                boost += 1.0
            if "add_training_unit_to_training_plan" in name:
                boost -= 1.0
        return boost

    def _retrieve_candidates(self, queries: list[str], per_query: int) -> dict[str, dict]:
        pool: dict[str, dict] = {}
        for q in queries:
            query_embedding = self.model.encode([q])[0].tolist()
            result = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=per_query,
                include=["documents", "metadatas", "distances"],
            )
            ids = result.get("ids", [[]])[0]
            documents = result.get("documents", [[]])[0]
            metadatas = result.get("metadatas", [[]])[0]
            distances = result.get("distances", [[]])[0]
            for chunk_id, doc, metadata, dist in zip(ids, documents, metadatas, distances):
                dist_f = float(dist)
                existing = pool.get(chunk_id)
                if existing is None or dist_f < existing["distance"]:
                    pool[chunk_id] = {
                        "chunk_id": chunk_id,
                        "distance": dist_f,
                        "metadata": metadata or {},
                        "content": doc or "",
                    }
        return pool

    def search(self, query: str, top_k: int = TOP_K, retrieve_k: int = 30) -> list[dict]:
        expanded_query = self.expand_query(query)
        all_queries = [expanded_query]
        per_query = max(10, retrieve_k // max(1, len(all_queries)))
        candidates = self._retrieve_candidates(all_queries, per_query=per_query)

        q_token_count = max(1, len(set(re.findall(r"[a-zA-Zа-яА-Я_]{3,}", expanded_query.lower()))))
        rows = []
        for item in candidates.values():
            metadata = item["metadata"]
            doc = item["content"]
            dist = item["distance"]
            lexical = self._lexical_score(expanded_query, metadata, doc)
            lexical_norm = lexical / q_token_count
            vector_strength = 1.0 / (1.0 + dist)
            boost = self._heuristic_boost(expanded_query, metadata)
            hybrid_score = (0.72 * vector_strength) + (0.20 * lexical_norm) + (0.08 * boost)
            rows.append(
                {
                    "chunk_id": item["chunk_id"],
                    "score_percent": round(min(100.0, hybrid_score * 100.0), 1),
                    "distance": dist,
                    "lexical_score": lexical,
                    "hybrid_score": hybrid_score,
                    "metadata": metadata,
                    "content": doc,
                }
            )
        rows.sort(key=lambda x: x["hybrid_score"], reverse=True)
        return rows[:top_k]
