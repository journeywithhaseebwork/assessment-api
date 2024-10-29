import json
import uuid
import logging
from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq
from langchain_core.output_parsers import StrOutputParser
from chromadb import Client
import os
from huggingface_hub import HfApi
from transformers import pipeline
from chromadb.utils import embedding_functions
from datetime import datetime
from flask import Flask, request, jsonify
import pytesseract
from PIL import Image
import io
import nltk
from dotenv import load_dotenv
import os
import requests
import docx
from pdf2image import convert_from_bytes
from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
import os
from sentence_transformers import SentenceTransformer
from flask_swagger_ui import get_swaggerui_blueprint

from chroma_databse import ChromaDBManager



logging.basicConfig(level=logging.INFO)
sentence_transformer_ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
chroma_client = Client()
parser = StrOutputParser()


extracted_text_store = {}


url = 'https://9cdb-14-3-30-48.ngrok-free.app/api/generate'

TOKEN_LIMIT = 4096
def estimate_token_count(prompt):
    return len(prompt.split())

def make_request(prompt):
    data = {
        "model": "llama3.1", # llama3.1, llama3.2, phi3.5, mixtral
        "prompt": prompt,
        "stream": False,
        "options": {
            "num_ctx": 15000
    },
    }
    try:
        response = requests.post(url, json=data)
        if response.status_code == 200:
            response_data = response.json()
            return response_data.get("response", "No response received")
        else:
            return f"Error: {response.status_code}, {response.text}"
    except requests.exceptions.RequestException as e:
        return f"Request failed: {str(e)}"
    
def save_content_to_html(content, filename):
    try:
        with open(filename, 'w', encoding='utf-8') as file:
            file.write(content)
        print(f"Content successfully saved to {filename}")
    except Exception as e:
        print(f"An error occurred while saving the file: {e}")


def generate_assessment_prompt(user_inputs):
    logging.info("generate_assessment_prompt")
    
    # Section details
    if 'sections' in user_inputs and user_inputs['sections']:
        sections_details = "\n".join([f"- **{name}**: {type_}" for section in user_inputs['sections'] for name, type_ in zip(section['name'], section['type'])])
    else:
        sections_details = "None provided."
    structure_details = "\n".join([f"- **{type_}**: {num}" for structure in user_inputs['structure'] for type_, num in zip(structure['type'], structure['number_of_question'])])

    types = [item["type"] for item in user_inputs["structure"]]

    prompt = f"""   
    Create a high-quality assessment based on these parameters:

    - Type: {user_inputs['assessment_type']}
    - Text: {user_inputs['extracted_text']}
    - Grade: {user_inputs['grade']}
    - Subject: {user_inputs['subject']}
    - Chapter: {user_inputs['chapter']}
    - School: {user_inputs['school']}
    - Difficulty: {user_inputs['difficulty']}
    - Marks: {user_inputs['marks_allocation']}
    - Sections: {sections_details}
    - Time: {user_inputs['time_limit']}
    - User Message: {user_inputs['user_message']}

    Instructions:
    1. Follow user's intent from User Message.
    2. Adhere to all parameters.
    3. Create a complete assessment with varied question types.
    4. Maintain specified difficulty level.
    5. Allocate marks as instructed.
    6. Structure assessment into specified sections.

    Format the response in HTML.
    """
    if "multiple_choice_questions" in structure_details:
        prompt += """
        For Multiple Choice Questions, use this structure:
        <div class="question">
            <p><strong>Q[number]:</strong> [Question text] ([marks] marks)</p>
            <ol type="a">
                <li>[Option A]</li>
                <li>[Option B]</li>
                <li>[Option C]</li>
                <li>[Option D]</li>
            </ol>
        </div>
        """

    # Check the structure for Fill in the blanks
    if "fill_in_the_blanks" in structure_details:
        prompt += """
        For Fill in the blanks, use this structure:
        <div class="question">
            <p><strong>Q[number]:</strong> [Question text] <strong>__________</strong> ([marks] marks)</p>
        </div>
        """

    # Check the structure for Match the column
    if "match_the_column" in structure_details:
        prompt += """
        <div class="question">
            <p><strong>Q[number]:</strong> Match the items in Column A with those in Column B ([marks] marks)</p>
            <table>
                <thead>
                    <tr>
                        <th>Column A</th>
                        <th>Column B</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td>A. [Item A1]</td>
                        <td>1. [Item B1]</td>
                    </tr>
                    <tr>
                        <td>B. [Item A2]</td>
                        <td>2. [Item B2]</td>
                    </tr>
                    <tr>
                        <td>C. [Item A3]</td>
                        <td>3. [Item B3]</td>
                    </tr>
                    <tr>
                        <td>D. [Item A4]</td>
                        <td>4. [Item B4]</td>
                    </tr>
                    <tr>
                        <td>E. [Item A5]</td>
                        <td>5. [Item B5]</td>
                    </tr>
                </tbody>
            </table>
        </div>
        """
    
    if "short_question_answer" in structure_details:
        """
        For Short Question Answer, use this structure:   
        <div class="short-answer-question">
            <p><strong>Q[number]:</strong> [Question text] ([marks] marks)</p>
            <textarea rows="4" cols="50" placeholder="Write your answer here..."></textarea>
        </div>
        """
    
    if "descriptive_question_answer" in structure_details:
        """
        For Descriptive Question Answer, use this structure:
        <div class="descriptive-question">
            <p><strong>Q[number]:</strong> [Question text] ([marks] marks)</p>
            <textarea rows="8" cols="50" placeholder="Write your detailed answer here..."></textarea>
        </div>
        """
    token_count = estimate_token_count(prompt)

    if token_count > TOKEN_LIMIT:
        return "Error: Token limit exceeded for generating result."
    response = make_request(prompt)
    return response

def generate_assessments(user_inputs):
    try:
        file_name = "assessment_prompt.docx"
        html_file_name = "assessment_prompt.html"
        generated_response = generate_assessment_prompt(user_inputs)
        save_content_to_html(generated_response, html_file_name)
        doc = docx.Document()
        for line in generated_response.splitlines():
            if line.strip() == "":
                continue
            if "**" in line:
                heading_text = line.replace("**", "").strip()
                if "Assessment Type" in heading_text or "Sections" in heading_text:
                    doc.add_heading(heading_text, level=1)
                else:
                    doc.add_heading(heading_text, level=2)
            else:
                doc.add_paragraph(line)
        working_directory = os.getcwd()
        file_path = os.path.join(working_directory, file_name)
        doc.save(file_path)

        logging.info(f"Generated Response: {generated_response}")

        if not generated_response:
            raise Exception("Failed to generate valid questions.")
        current_dateTime = datetime.now()
        formatted_dateTime = current_dateTime.strftime("%Y_%m_%d_%H_%M_%S_%f")
        collection_name = f"{user_inputs['grade']}_{user_inputs['subject']}_{formatted_dateTime}".replace(" ", "_")
        collection = chroma_client.create_collection(collection_name)
        embeddings = sentence_transformer_ef(generated_response)
        document_base_id = str(uuid.uuid4())
        school = user_inputs["school"]
        grade = user_inputs["grade"]
        subject = user_inputs["subject"]
        assessment_data = []
        for i, text in enumerate(generated_response):
            document_id = f"{document_base_id}_{i + 1}"
            metadata = {
                'grade': grade,
                'subject': subject,
                'school': school,
                'created_at': formatted_dateTime
            }
            collection.add(
                documents=[text],
                embeddings=[embeddings[i]],
                metadatas=[metadata],
                ids=document_id
            )
        assessment_data.append(text)
        collection_details = {
            "name": collection_name,
            "documents_count": len(assessment_data),
            "generated_response": generated_response
        }

        return jsonify({
            "assessment": {
                "message": "Assessment prepared successfully.",
                "assessment_data": assessment_data,
                "collections": collection_details
            }
        })

    except Exception as e:
        logging.error(f"Error in generate_assessments: {e}")
        return jsonify({
            "assessment": {
                "error": str(e)
            }
        })

nltk.download('punkt')
app = Flask(__name__)
extracted_text_store = {}

SWAGGER_URL = '/swagger'
API_URL = '/static/swagger.yaml'
swaggerui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={
        'app_name': "Swagger Flask Example"
    }
)
app.register_blueprint(swaggerui_blueprint, url_prefix=SWAGGER_URL)

@app.route('/generate-assessment/', methods=['POST'])
def create_assessment():
    user_inputs = request.json
    return generate_assessments(user_inputs)

UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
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

current_id = 0
@app.route('/upload_files', methods=['POST'])
def upload_files():
    global current_id
    current_id += 1
    parent_id = str(current_id)
    grade = request.form.get('grade')
    subject = request.form.get('subject')
    chapter = request.form.get('chapter')
    school = request.form.get('school')
    syllabus = request.form.get('syllabus')

    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file part'}), 400
        files = request.files.getlist('file')
        all_pages = []

        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file_ext = filename.rsplit('.', 1)[1].lower()
                
                if file_ext in ['png', 'jpg', 'jpeg']:
                    image_bytes = file.read()
                    pages = extract_text_from_image(image_bytes)
                    all_pages.append({
                        "filename": filename,
                        "pages": pages
                    })
                elif file_ext == 'pdf':
                    pdf_bytes = file.read()
                    pdf_pages = extract_text_from_pdf(pdf_bytes)
                    all_pages.append({
                        "filename": filename,
                        "pages": pdf_pages
                    })

        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="assessment")

        documents = []
        for item in all_pages:
            if "pages" in item:
                documents.extend(item["pages"])

        embedding_function = SentenceTransformer("all-MiniLM-L6-v2")
        embeddings = [embedding_function.encode(doc).tolist() for doc in documents]

        db_manager.add_documents(
            collection=collection,
            documents=documents,
            ids=[f"{parent_id}_doc{i}" for i in range(len(documents))],
            embeddings=embeddings,
            metadatas=[{
                "parent_id": parent_id,
                "chapter": chapter,
                "grade": grade,
                "school": school,
                "subject": subject,
                "syllabus": syllabus
            } for _ in range(len(documents))]
        )

        return jsonify({
            "parent_id": parent_id,
            "files": all_pages,
            "grade": grade,
            "subject": subject,
            "chapter": chapter,
            "school": school,
            "syllabus": syllabus,
            "success": "Chapter has been uploaded successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


    

@app.route('/retrieve_data', methods=['GET'])
def retrieve_data():
    grade = request.args.get('grade')
    subject = request.args.get('subject')
    chapter = request.args.get('chapter')
    school = request.args.get('school')
    syllabus = request.args.get('syllabus')

    try:
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="assessment")
        where_clause = {"chapter": {"$eq": chapter}}

        combined_results = db_manager.get_documents(collection, where=where_clause)

        retrieved_documents = []
        for doc, meta in zip(combined_results['documents'], combined_results['metadatas']):
            if (
                meta.get("chapter") == chapter and
                meta.get("grade") == grade and
                meta.get("school") == school and
                meta.get("subject") == subject and
                meta.get("syllabus") == syllabus
            ):
                retrieved_documents.append({"document": doc, "metadata": meta})

        if not retrieved_documents:
            return jsonify({
                "error": "No data available matching the provided parameters"
            }), 404

        return jsonify({
            "grade": grade,
            "subject": subject,
            "chapter": chapter,
            "school": school,
            "syllabus": syllabus,
            "retrieved_documents": retrieved_documents,
            "success": "Data has been retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/retrieve_by_id', methods=['GET'])
def retrieve_data_by_id():
    doc_id = request.args.get('id')
    try:
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="assessment")
        results = db_manager.get_documents(collection, ids=[doc_id])
        if not results['documents']:
            return jsonify({
                "error": "No data available matching the provided ID"
            }), 404
        retrieved_document = {
            "document": results['documents'][0],
            "metadata": results['metadatas'][0]
        }

        return jsonify({
            "id": doc_id,
            "retrieved_document": retrieved_document,
            "success": "Data has been retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/retrieve_by_parent_id', methods=['GET'])
def retrieve_by_parent_id():
    parent_id = request.args.get('parent_id')

    try:
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="assessment")
        results = db_manager.get_documents(collection, where={"parent_id": {"$eq": parent_id}})
        if not results['documents']:
            return jsonify({
                "error": "No data available matching the provided Parent ID"
            }), 404
        retrieved_documents = [
            {"document": doc, "metadata": meta}
            for doc, meta in zip(results['documents'], results['metadatas'])
        ]

        return jsonify({
            "parent_id": parent_id,
            "retrieved_documents": retrieved_documents,
            "success": "Data has been retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
    
@app.route('/get_all_parent_ids_metadata', methods=['GET'])
def get_all_parent_ids_metadata():
    try:
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="assessment")
        results = db_manager.get_documents(collection, include=["metadatas"])
        parent_ids_metadata = {}
        for meta in results['metadatas']:
            parent_id = meta['parent_id']
            if parent_id not in parent_ids_metadata:
                parent_ids_metadata[parent_id] = meta

        return jsonify({
            "parent_ids_metadata": parent_ids_metadata,
            "success": "Parent IDs and their metadata have been retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/get_data', methods=['GET'])
def get_data():
    try:
        with open("sample.json", "r") as infile:
            data = json.load(infile)
        return jsonify(data)

    except FileNotFoundError:
        return jsonify({"error": "Data not found"}), 404
    except json.JSONDecodeError:
        return jsonify({"error": "Error reading data"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)
    app.run(host='0.0.0.0', port=3000, debug=True)