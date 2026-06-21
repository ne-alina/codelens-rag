# CodeLens RAG

Семантический поиск по Python-кодовой базе для кейса 3 чемпионата ГК «Ростелеком» (*CodeLens RAG*).

Пользователь вводит вопрос на естественном языке (русском или английском) — система находит **5 наиболее релевантных фрагментов кода** из проекта [gymhero](https://github.com/JakubPluta/gymhero) (FastAPI-приложение для тренировочных планов).

---


## Что делает система

| Этап | Действие |
|------|----------|
| **Индексация** | Python-файлы режутся на функции/классы/методы, каждый фрагмент превращается в вектор и сохраняется в ChromaDB |
| **Поиск** | Запрос пользователя тоже превращается в вектор; система находит близкие фрагменты и возвращает top-5 |
| **Интерфейс** | Streamlit показывает найденные фрагменты с подсветкой синтаксиса и процентом релевантности |
| **Оценка** | Скрипт `evaluate.py` прогоняет 15 эталонных вопросов и сохраняет `results.json` для проверки жюри |

**Важно:** система **не генерирует** ответ текстом (нет LLM/Ollama). Она только **находит** куски кода. Это соответствует обязательному scope кейса.

---

## Текущие показатели

| Показатель | Значение |
|------------|----------|
| Проиндексировано чанков | 155 |
| Python-файлов в индексе | 47 (`gymhero/gymhero/*.py`) |
| Precision@5 (Total score) | **0.944** |
| Модель эмбеддингов | `paraphrase-multilingual-MiniLM-L12-v2` (384 измерения) |

---

## Архитектура

Система устроена как **умный каталог кода**: один раз мы «раскладываем» весь проект gymhero по полочкам (индекс), а потом по любому вопросу быстро находим 5 самых подходящих фрагментов (поиск).

Никакого ChatGPT в ответах нет — только **retrieval**: нашли код → показали пользователю.

---

### Два режима работы

| Режим | Когда | Команда | Результат |
|-------|--------|---------|-----------|
| **Индексация** | Один раз (или после смены кода) | `python index.py ...` | Папка `storage/chroma/` с векторами |
| **Поиск** | Каждый запрос пользователя | `app.py` или `evaluate.py` | Top-5 фрагментов кода |

Пока индекс не построен, поиск работать не будет.

---

### Схема целиком

```mermaid
flowchart LR
    subgraph offline [Оффлайн: строим индекс]
        PY["47 .py файлов\ngymhero/gymhero/"]
        CH["chunker.py\nнарезка AST"]
        IX["indexer.py\nэмбеддинги"]
        DB[("ChromaDB\nstorage/chroma")]
        PY --> CH --> IX --> DB
    end

    subgraph online [Онлайн: отвечаем на вопрос]
        Q["Вопрос RU/EN"]
        SR["search.py\nexpansion + rerank"]
        OUT["5 chunk_id + код"]
        Q --> SR
        DB --> SR
        SR --> OUT
    end

    OUT --> UI["app.py\nStreamlit"]
    OUT --> EV["evaluate.py\nresults.json"]
    EV --> SC["score.py\nPrecision@5"]
```

**Слева** — подготовка (медленно, ~минута). **Справа** — поиск (быстро, доли секунды после загрузки модели).

---

### Аналогия: библиотека

| Реальный мир | Наш проект |
|--------------|------------|
| Книга разбита на главы | Файл `.py` разбит на функции/классы (**чанки**) |
| У каждой главы номер на полке | У каждого чанка свой **`chunk_id`** |
| Краткое описание главы для каталога | Текст: path + name + docstring + код |
| «Отпечаток смысла» описания | **Вектор** из 384 чисел (эмбеддинг) |
| Картотека всех отпечатков | **ChromaDB** |
| Читатель задаёт вопрос | Пользователь в Streamlit |
| Библиотекарь ищет похожие главы | **search.py** |

---

### Индексация: что происходит по шагам

Запуск: `python index.py dataset_case3_v1.0_fix/codebase_python/gymhero`

```
gymhero/gymhero/*.py
        │
        ▼  chunker.py
   155 чанков (функции, классы, методы)
   ID: gymhero/security.py:create_access_token:12
        │
        ▼  indexer.py
   Текст карточки → модель sentence-transformers → вектор [384 числа]
        │
        ▼  ChromaDB
   storage/chroma/  (ids + vectors + текст + metadata)
```

**chunker.py** читает Python через `ast` и не режет файлы «по 500 символов», а по смысловым блокам — так требует `score.py` и эталоны в `eval_questions.json`.

**indexer.py** перед эмбеддингом обогащает текст: добавляет path, имя функции и docstring — модели проще связать вопрос «где токен» с `create_access_token`.

---

### Поиск: что происходит по шагам

Запуск: ввод в Streamlit **или** `python evaluate.py`

```
«как создаётся токен?»
        │
        ▼  search.py — expansion
«как создаётся токен create_access_token get_token ...»
        │
        ▼  ChromaDB
~30 ближайших чанков по вектору
        │
        ▼  search.py — hybrid rerank
Пересчёт оценки: смысл + слова + эвристики
        │
        ▼
5 лучших → экран или results.json
```

Подробности формулы rerank — в разделе [Как работает поиск](#как-работает-поиск).

---

### Кто за что отвечает

| Файл | Роль | Запускается |
|------|------|-------------|
| `index.py` | Точка входа индексации | Вручную, 1 раз |
| `src/codelens/chunker.py` | Нарезка кода | Из `indexer.py` |
| `src/codelens/indexer.py` | Векторы → ChromaDB | Из `index.py` |
| `src/codelens/search.py` | Поиск и ранжирование | Из `app.py` / `evaluate.py` |
| `src/codelens/config.py` | Пути, модель, TOP_K=5 | Импортируется везде |
| `app.py` | Веб-UI для демо | `python -m streamlit run app.py` |
| `evaluate.py` | 15 вопросов → `results.json` | Перед сдачей метрики |
| `dataset_case3_v1.0_fix/score.py` | Подсчёт Precision@5 | Проверка жюри |

Ядро логики — в **`src/codelens/`**. Файлы в корне — тонкие обёртки для CLI и UI.

---

### Что хранится в ChromaDB (одна запись = один чанк)

| Поле | Пример | Зачем |
|------|--------|--------|
| `id` | `gymhero/security.py:create_access_token:12` | Идентификатор для `score.py` |
| `embedding` | 384 float | Поиск по смыслу |
| `document` | path + name + docstring + код | Показ в UI, лексический скор |
| `metadata` | path, name, type, start_line… | Подписи в интерфейсе |

Папка `storage/chroma/` в git не попадает — у каждого разработчика строится локально командой `index.py`.

---

### Ключевые технологии

| Технология | Роль в проекте |
|------------|----------------|
| **AST** (`ast`) | Понять структуру Python-файла, вырезать функции и классы |
| **sentence-transformers** | Превратить текст в вектор; одна модель на индекс и поиск |
| **ChromaDB** | Хранить и быстро искать среди 155 векторов |
| **Streamlit** | Простой веб-интерфейс без фронтенда |

Модель **`paraphrase-multilingual-MiniLM-L12-v2`** выбрана потому, что запросы бывают на **русском**, а код — на **английском**.

---

### Поток данных в одном абзаце

Код gymhero режется на 155 чанков → каждый чанк становится вектором → векторы лежат в ChromaDB. Пользователь пишет вопрос → вопрос тоже становится вектором → ChromaDB отдаёт ~30 похожих чанков → `search.py` уточняет порядок → пять лучших показываются в Streamlit или пишутся в `results.json` для `score.py`.

---

## Структура проекта

```
проект2/
├── src/codelens/           # Ядро системы
│   ├── config.py           # Пути, имя модели, TOP_K
│   ├── chunker.py          # Нарезка кода через AST
│   ├── indexer.py          # Эмбеддинги + запись в ChromaDB
│   └── search.py           # Поиск, expansion, hybrid rerank
├── index.py                # CLI: построить индекс
├── app.py                  # Streamlit-интерфейс
├── evaluate.py             # Пакетная оценка на eval_questions.json
├── results.json            # Результаты для score.py (генерируется)
├── requirements.txt
├── storage/chroma/         # Локальная БД векторов (не в git)
└── dataset_case3_v1.0_fix/ # Датасет организаторов (не изменять)
    ├── codebase_python/gymhero/
    ├── eval_questions.json
    └── score.py
```

---

## Модули `src/codelens/`

### `config.py`

Центральные настройки: пути к датасету, ChromaDB, имя модели, `TOP_K = 5`.

### `chunker.py` — нарезка кода

Используется стандартный модуль **`ast`** (Abstract Syntax Tree).

**Что попадает в индекс:**

- функции верхнего уровня (`def` / `async def`);
- классы (`class`);
- методы классов с именем `ClassName.method_name`.

**Что не индексируется:** вложенные функции внутри других функций, импорты отдельно, комментарии вне узлов AST.

**Формат `chunk_id`** (обязателен для `score.py`):

```
{relative_path}:{name}:{start_line}
```

Пример:

```
gymhero/security.py:create_access_token:12
```

- `relative_path` — путь от корня репозитория gymhero, слэши `/`;
- `name` — имя функции, класса или `Class.method`;
- `start_line` — номер строки начала узла в AST.

`score.py` допускает отклонение **±2 строки** от эталона.

### `indexer.py` — построение индекса

Для каждого чанка формируется текст, который «видит» модель:

```
path: gymhero/security.py
name: create_access_token
type: function
docstring: ...

<исходный код функции>
```

Далее `SentenceTransformer` считает эмбеддинги батчами и сохраняет в ChromaDB:

- `ids` — `chunk_id`;
- `embeddings` — вектор 384 float;
- `documents` — текст чанка;
- `metadatas` — path, name, type, строки и т.д.

### `search.py` — поиск

Поиск состоит из нескольких шагов (подробнее в разделе [Как работает поиск](#как-работает-поиск)).

Класс `CodeSearch` загружает ChromaDB и модель, метод `search(query, top_k=5)` возвращает список результатов.

---

## Как работает поиск

Базовый RAG из условия кейса: *запрос → вектор → top-5 из ChromaDB*.

Мы добавили **гибридный пайплайн**, чтобы поднять Precision@5 с ~0.72 до **0.944**:

```
Запрос пользователя
       │
       ▼
① Rule-based query expansion
   (русский запрос дополняется английскими терминами из кодовой базы)
       │
       ▼
② ChromaDB: ~30 кандидатов по векторному сходству
       │
       ▼
③ Hybrid rerank — пересчёт оценки для каждого кандидата
       │
       ▼
④ Top-5 → UI или results.json
```

### ① Query expansion (без LLM)

Если в запросе есть ключевые слова, к нему дописываются связанные термины из gymhero.

| Тема в запросе | Примеры добавляемых терминов |
|----------------|------------------------------|
| токен, auth | `create_access_token`, `get_token`, `get_current_user` |
| пагинация | `get_pagination_params`, `limit`, `offset` |
| config, settings | `Settings`, `get_settings`, `LocalDevSettings` |
| postgres, БД | `build_sqlalchemy_database_url_from_settings` |

Зачем: вопросы на русском, код на английском — expansion помогает модели найти нужные функции.

### ② Retrieval из ChromaDB

По расширенному запросу ChromaDB возвращает ближайшие фрагменты (~30 кандидатов).

### ③ Hybrid rerank

Для каждого кандидата считается итоговый скор:

```
hybrid = 0.72 × (1 / (1 + distance))
       + 0.20 × (совпадение слов запроса и чанка)
       + 0.08 × (доменные эвристики)
```

| Компонент | Доля | Смысл |
|-----------|------|--------|
| Вектор | 72% | Семантическая близость (эмбеддинги) |
| Лексика | 20% | Совпадение токенов (имя функции, path, docstring, код) |
| Эвристики | 8% | Ручные бонусы под типовые темы кодовой базы |

Результаты сортируются по `hybrid` — возвращаются top-5.

### Relevance % в интерфейсе

В Streamlit показывается `Relevance: XX%` — это **тот же hybrid score × 100**, абсолютная шкала (первый результат **не** принудительно 100%).

- **80–100%** — сильное совпадение;
- **30–60%** — умеренное;
- **&lt;15%** — слабая связь (часто при однословных запросах вроде `http`).

Проценты **не влияют** на метрику жюри. Жюри смотрит только `results.json` и `score.py`.

---

## Установка

**Требования:** Python 3.10–3.12 (рекомендуется 3.12). На Python 3.14 зависимости могут не установиться.

```bash
python -m pip install -r requirements.txt
```

При первом запуске модель скачивается с Hugging Face (~400 МБ). Предупреждение `HF_TOKEN` можно игнорировать — для локальной работы токен не обязателен.

---

## Запуск

### 1. Построить индекс (один раз или после изменения кода)

```bash
python index.py dataset_case3_v1.0_fix/codebase_python/gymhero
```

Ожидаемый вывод:

```
Indexing complete
Files processed: 47
Chunks saved: 155
```

Индекс сохраняется в `storage/chroma/`. Папка в `.gitignore` — в репозиторий не коммитится.

### 2. Запустить веб-интерфейс

```bash
python -m streamlit run app.py
```

> Используйте `python -m streamlit`, а не просто `streamlit run` — так гарантируется тот же Python, куда установлены зависимости.

Откройте в браузере адрес из терминала (обычно `http://localhost:8501`).

### 3. Сгенерировать results.json для жюри

```bash
python evaluate.py
```

Скрипт прогоняет все 15 вопросов из `eval_questions.json` и сохраняет `results.json`.

### 4. Посчитать метрику Precision@5

```bash
python dataset_case3_v1.0_fix/score.py --predictions results.json --questions dataset_case3_v1.0_fix/eval_questions.json
```

Смотрите строку **`Total score:`** — это итоговая метрика для защиты.

---

## Формат results.json

```json
[
  {
    "question_id": "q_01",
    "top_5_chunks": [
      "gymhero/security.py:create_access_token:12",
      "gymhero/config.py:Settings:11",
      "gymhero/api/routes/auth.py:login_for_access_token:19",
      "gymhero/exceptions.py:_get_credential_exception:5",
      "gymhero/api/dependencies.py:get_token:35"
    ]
  }
]
```

- ровно **15** объектов (по одному на каждый `question_id`);
- в каждом — **5** `chunk_id` (допускается меньше, но метрика может снизиться).

---

## Примеры запросов для демонстрации

1. `как в проекте создаётся токен доступа и какой срок его жизни?`
2. `how does the project verify a JWT token from an incoming request?`
3. `где в проекте проверяется, является ли пользователь суперпользователем?`
4. `what database session management strategy does the project use for FastAPI endpoints?`
5. `как в проекте реализована пагинация запросов к базе данных и где задаются параметры по умолчанию?`

Дополнительные примеры без эталонов — в `dataset_case3_v1.0_fix/sample_queries.txt`.

---

## Отличия от минимального примера в условии кейса

| Компонент | Пример в README датасета | Наше решение |
|-----------|--------------------------|--------------|
| Хранение векторов | словарь в памяти | ChromaDB на диске |
| Поиск | cosine similarity, top-5 | retrieve ~30 + hybrid rerank → top-5 |
| Запрос | как есть | rule-based expansion |
| Модель | bge-m3 (пример) | multilingual MiniLM (RU + EN) |
| UI | нет | Streamlit + relevance % |
| LLM / Ollama | опционально на слайдах | не реализовано |

Query expansion и rerank **разрешены** FAQ датасета: оценивается итоговая метрика, а не способ её достижения.

---

## Частые проблемы

### `ModuleNotFoundError: chromadb` при запуске Streamlit

Streamlit запущен из другого Python (например 3.14). Решение:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

### «Индекс не найден» в UI

Сначала выполните `python index.py ...` (см. раздел [Запуск](#запуск)).

### Странные UUID-папки в `storage/chroma/`

Это внутреннее хранилище ChromaDB, не файлы проекта. При повторной индексации могут оставаться пустые папки от старых прогонов. Для чистого состояния:

```bash
# Windows PowerShell
Remove-Item -Recurse -Force storage\chroma
python index.py dataset_case3_v1.0_fix/codebase_python/gymhero
```

### Долгая первая загрузка

При первом поиске в сессии загружается модель эмбеддингов (~10–30 с). Последующие запросы — быстрее (десятки–сотни мс).

### Relevance % кажется низким

Абсолютная шкала строгая: 25% при запросе `http` — нормально, если совпадение слабое. Для оценки качества смотрите `Total score` из `score.py`, а не проценты в UI.

---

## Зависимости

| Пакет | Назначение |
|-------|------------|
| `sentence-transformers` | Эмбеддинги текста и кода |
| `chromadb` | Векторная база данных |
| `streamlit` | Веб-интерфейс |
| `numpy` | Зависимость ML-стека |

---

## Лицензия кодовой базы

Исходный код gymhero распространяется по лицензии MIT (см. `dataset_case3_v1.0_fix/codebase_python/gymhero/LICENSE`).

Датасет подготовлен организаторами чемпионата ГК «Ростелеком», 2026.
