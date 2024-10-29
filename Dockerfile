FROM python:3.9-slim

RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    libtesseract-dev \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# If chroma is a Python package, ensure it's in your requirements.txt
# RUN pip install chroma

RUN python -m nltk.downloader punkt punkt_tab

COPY . .

EXPOSE 5000

# Command to run both servers
CMD ["sh", "-c", "run.py & chroma run --path db"]
