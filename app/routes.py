from flask import Blueprint, request, jsonify, current_app, render_template
from .utils import ChromaDBManager, generate_assessments
from .services import allowed_file, extract_text_from_pdf, save_content_to_html, extract_text_from_image
from sentence_transformers import SentenceTransformer
from flask_swagger_ui import get_swaggerui_blueprint
from werkzeug.utils import secure_filename
import json
import os
import uuid
from flask import send_from_directory
import logging
main = Blueprint('main', __name__)

SWAGGER_URL = '/swagger'
API_URL = '/static/swagger.yaml'
swaggerui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={
        'app_name': "Assessment-Master"
    }
)
main.register_blueprint(swaggerui_blueprint, url_prefix=SWAGGER_URL)

@main.route('/', methods=['GET'])
def index():
    return render_template('index.html')

@main.route('/generate-assessment/', methods=['POST'])
def create_assessment():
    user_inputs = request.json
    return generate_assessments(user_inputs)

def generate_parent_id():
    return str(uuid.uuid4())

current_id = 0
@main.route('/upload_files', methods=['POST'])
def upload_files():
    # return jsonify({ 'error' : request.form}),400
    global current_id
    current_id += 1
    parent_id = generate_parent_id() #str(current_id)
    grade = request.form.get('grade')
    subject = request.form.get('subject')
    chapter = request.form.get('chapter')
    school = request.form.get('school')
    syllabus = request.form.get('syllabus')
    module = request.form.get('module')
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file attached'}), 400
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
                "syllabus": syllabus,
                "module": module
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
            "module": module,
            "success": "Assignment has been uploaded successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


    

@main.route('/retrieve_data', methods=['GET'])
def retrieve_data():
    grade = request.args.get('grade')
    subject = request.args.get('subject')
    chapter = request.args.get('chapter')
    school = request.args.get('school')
    syllabus = request.args.get('syllabus')

    try:
        db_manager = ChromaDBManager()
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


@main.route('/retrieve_by_id', methods=['GET'])
def retrieve_data_by_id():
    doc_id = request.args.get('id')
    try:
        db_manager = ChromaDBManager()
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

@main.route('/retrieve_by_parent_id', methods=['GET'])
def retrieve_by_parent_id():
    parent_id = request.args.get('parent_id')

    try:
        db_manager = ChromaDBManager()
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
    
    
@main.route('/get_all_parent_ids_metadata', methods=['GET'])
def get_all_parent_ids_metadata():
    try:
        db_manager = ChromaDBManager()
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


@main.route('/get_data', methods=['GET'])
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
    
data = {
    "class": list(range(1, 11)),
    "subjects": ["Math", "English", "Social Studies", "Physics", "Chemistry", "Biology"],
    "question_type": ["Multiple Choice Question", "Fill in the Blanks", "True/False", "Match The Column"]
}

@main.route('/get-data', methods=['GET'])
def get_array_data():
    return jsonify(data)

@main.route('/clear_collection', methods=['GET'])
def clear_collection():
    try:
        # Initialize ChromaDB manager with the correct persist directory
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")

        # Get or create the collection (this does not delete the collection itself)
        collection = db_manager.get_or_create_collection(name="assessment")

        # Retrieve all documents from the collection
        results = db_manager.get_documents(collection)

        # Extract document IDs and metadata
        document_ids = results.get('ids', [])
        if not document_ids:
            return jsonify({"message": "No documents to delete in the collection"}), 200
        
        # Proceed with deleting documents using the extracted IDs
        db_manager.delete_documents(collection=collection, ids=document_ids)

        return jsonify({
            "success": "All documents have been deleted from the collection, collection structure is intact"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# The files directory inside the container
UPLOAD_FOLDER = '/app/files'

@main.route('/download/<filename>')
def download_file(filename):
    try:
        # Construct the full file path inside /app/files
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        logging.debug(f"Full file path: {file_path}")

        # Check if the file exists
        if os.path.exists(file_path):
            logging.debug(f"File found at: {file_path}")
            return send_from_directory(UPLOAD_FOLDER, filename)
        else:
            logging.error(f"File not found at: {file_path}")
            return jsonify({"error": "File not found"}), 404
    except Exception as e:
        logging.error(f"Error serving file: {str(e)}")
        return jsonify({"error": str(e)}), 500






