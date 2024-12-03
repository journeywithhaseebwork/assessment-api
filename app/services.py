from PIL import Image
import io
import pytesseract
from pdf2image import convert_from_bytes
from transformers import AutoTokenizer
import os

tokenizer = AutoTokenizer.from_pretrained("bert-base-uncased")
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_image(image_bytes): 
    img = Image.open(io.BytesIO(image_bytes)) 
    extracted_text = pytesseract.image_to_string(img) 
    sentences = tokenizer.tokenize(extracted_text) 
    return sentences

def extract_text_from_pdf(pdf_bytes): 
    images = convert_from_bytes(pdf_bytes) 
    all_sentences = [] 
    for page_num, img in enumerate(images, start=1): 
        img_bytes = io.BytesIO() 
        img.save(img_bytes, format='JPEG') 
        img_bytes.seek(0) 
        sentences = extract_text_from_image(img_bytes.read()) 
        all_sentences.append({ "page": page_num, "sentences": sentences }) 
    return all_sentences

def save_content_to_html(content, filename):
    try:
        
        files_directory = os.path.join(os.getcwd(), 'files')  
        if not os.path.exists(files_directory):
            os.makedirs(files_directory)  
            print(f"Created directory: {files_directory}")
        file_path = os.path.join(files_directory, filename)
        with open(file_path, 'w', encoding='utf-8') as file:
            file.write(content)
        
        print(f"Content successfully saved to {file_path}")

    except Exception as e:
        print(f"An error occurred while saving the file: {e}")