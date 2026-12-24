FROM python:3.14-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY tri_documents tri_documents
USER nobody
CMD ["uvicorn", "tri_documents.service:app", "--host", "127.0.0.1", "--port", "8000"]
