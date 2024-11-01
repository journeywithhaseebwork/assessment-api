FROM python:3.10
WORKDIR /app

RUN apt-get update && \
    apt-get install -y tesseract-ocr libtesseract-dev poppler-utils && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN pip install chroma


EXPOSE 5000

CMD ["python", "run.py"]
# EXPOSE 8000

# CMD ["gunicorn", "-w", "4", "-b", "127.0.0.1:5000", "app:create_app()"]

# CMD ["gunicorn", "app:create_app()", "--bind 0.0.0.0:3000"]

# CMD ["chroma", "run", "--path", "/app/db"]