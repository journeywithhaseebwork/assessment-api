FROM python:3.10
WORKDIR /app

RUN apt-get update && \
    apt-get install -y tesseract-ocr libtesseract-dev poppler-utils && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN mkdir -p /usr/share/nltk_data/tokenizers/punkt/ 
RUN python -m nltk.downloader -d /usr/share/nltk_data punkt

EXPOSE 5000

CMD ["python", "run.py"]