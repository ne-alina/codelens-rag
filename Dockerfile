FROM python:3.12-slim

WORKDIR /app

# Копируем зависимости и устанавливаем
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем весь проект
COPY . .

# Строим индекс при сборке образа
RUN python index.py dataset_case3_v1.0_fix/codebase_python/gymhero

# Открываем порт Streamlit
EXPOSE 8501

# Запускаем веб-интерфейс
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
