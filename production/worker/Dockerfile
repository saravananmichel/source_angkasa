FROM python:3.12-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-msa libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY ocr/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY ocr/*.py /app/ocr/
COPY production/worker/server.py /app/worker/server.py
RUN useradd --system --uid 10001 --create-home worker
USER 10001
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT ["python","/app/worker/server.py"]
