# --- Yemek Tarifi & Beslenme Optimizasyonu API ---
# Python 3.11 slim: tam Python imajından çok daha küçük, gereksiz araçları içermez
FROM python:3.11-slim

# Konteyner içindeki çalışma dizini
WORKDIR /app

# Sistem seviyesinde derleyici araçları (bazı Python paketleri - örn. torch
# bağımlılıkları - derleme sırasında bunlara ihtiyaç duyabilir)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# --- Katman önbellekleme (layer caching) optimizasyonu ---
# requirements.txt'i ayrı kopyalayıp kurmak önemli: kod her değiştiğinde
# Docker'ın ~500MB'lık torch/sentence-transformers bağımlılıklarını yeniden
# kurmasını engeller. Sadece requirements.txt değişirse bu katman yeniden
# çalışır, aksi halde Docker cache'den kullanır.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Uygulama kodunu kopyala (bu katman sık değişir, o yüzden en sona konur)
COPY main.py semantic_matcher.py nutrition.py ./
COPY recipes.json nutrition_db.json ./

# HuggingFace model cache'i için ortam değişkeni - docker-compose'daki
# volume ile eşleştirilerek konteyner yeniden başlatıldığında modelin
# tekrar tekrar indirilmesi önlenir.
ENV HF_HOME=/app/.cache/huggingface

EXPOSE 8000

# Basit sağlık kontrolü - konteyner "healthy" mi diye Docker'ın anlaması için
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
