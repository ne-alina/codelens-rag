import streamlit as st
import ollama
from src.codelens.search import CodeSearch

st.set_page_config(page_title="CodeLens RAG", layout="wide")
st.title("CodeLens RAG")
st.caption("Semantic code search over gymhero Python codebase")

@st.cache_resource
def get_searcher() -> CodeSearch:
    return CodeSearch()

# Режим работы
mode = st.radio("Режим", ["🔍 Поиск", "💬 Чат с AI"], horizontal=True)

query = st.text_input("Введите запрос (RU/EN)", placeholder="Как в проекте создаётся токен доступа?")
top_k = st.slider("Top-K", min_value=1, max_value=10, value=5)

if st.button("Поиск"):
    if not query.strip():
        st.warning("Введите непустой запрос.")
        st.stop()

    try:
        searcher = get_searcher()
    except Exception:
        st.error("Индекс не найден. Сначала выполните: python index.py <repo_path>")
        st.stop()

    with st.spinner("Ищу релевантные фрагменты..."):
        rows = searcher.search(query=query, top_k=top_k)

    if not rows:
        st.info("Ничего не найдено.")
    else:
        st.success(f"Найдено результатов: {len(rows)}")
        for i, row in enumerate(rows, start=1):
            meta = row.get("metadata", {}) or {}
            st.markdown(
                f"### {i}. `{row['chunk_id']}`  \n"
                f"Path: `{meta.get('path', '-')}` | "
                f"Type: `{meta.get('chunk_type', '-')}` | "
                f"Relevance: **{row['score_percent']}%**"
            )
            st.code(row.get("content", ""), language="python")

        # LLM-режим
        if mode == "💬 Чат с AI":
            st.divider()
            st.subheader("🤖 Ответ AI")

            context = "\n\n".join([
                f"# {row.get('chunk_id', '')}\n{row.get('content', '')}"
                for row in rows
            ])

            prompt = f"""Ты помощник разработчика. Тебе дан вопрос и фрагменты кода из Python-проекта.
Ответь на вопрос на русском языке, опираясь на предоставленный код.

Вопрос: {query}

Фрагменты кода:
{context}

Дай чёткий и понятный ответ."""

            with st.spinner("AI генерирует ответ..."):
                try:
                    response = ollama.chat(
                        model="mistral",
                        messages=[{"role": "user", "content": prompt}]
                    )
                    answer = response["message"]["content"]
                    st.markdown(answer)
                except Exception as e:
                    st.error(f"Ошибка Ollama: {e}. Убедитесь что Ollama запущена.")
