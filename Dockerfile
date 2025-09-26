# generador_preguntas/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Reusar requirements del servidor
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el código del generador
COPY . .

CMD ["python3", "main.py"]
