from PIL import Image
import io
import pytesseract
import nltk
from pdf2image import convert_from_bytes

nltk.download('punkt')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_image(image_bytes):
    img = Image.open(io.BytesIO(image_bytes))
    extracted_text = pytesseract.image_to_string(img)
    sentences = nltk.sent_tokenize(extracted_text)
    return sentences

def extract_text_from_pdf(pdf_bytes):
    images = convert_from_bytes(pdf_bytes)
    all_sentences = []
    for page_num, img in enumerate(images, start=1):
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='JPEG')
        img_bytes.seek(0)

        sentences = extract_text_from_image(img_bytes.read())
        all_sentences.append({
            "page": page_num,
            "sentences": sentences
        })
    return all_sentences

def extract_text_from_image(image_bytes):
    img = Image.open(io.BytesIO(image_bytes))
    extracted_text = pytesseract.image_to_string(img)
    sentences = nltk.sent_tokenize(extracted_text)
    return sentences

def save_content_to_html(content, filename):
    try:
        with open(filename, 'w', encoding='utf-8') as file:
            file.write(content)
        print(f"Content successfully saved to {filename}")
    except Exception as e:
        print(f"An error occurred while saving the file: {e}")