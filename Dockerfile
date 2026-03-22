FROM python:3.11-slim

# System dependencies for LightFM (needs gcc for C extensions)
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc build-essential && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create data directories (SQLite DB and model artefacts live here)
RUN mkdir -p data/processed data/raw data/sample

EXPOSE 8000

# Default command: run the FastAPI server
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
