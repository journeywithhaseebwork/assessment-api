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
    user_id = request.form.get('user_id')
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

        db_manager = ChromaDBManager()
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
                "module": module,
                "user_id": user_id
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
    parent_ids = request.args.get('parent_id')

    if not parent_ids:
        return jsonify({"error": "parent_id is required"}), 400
    
    parent_ids_list = parent_ids.split(',')

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="assessment")

        results = db_manager.get_documents(collection, where={"parent_id": {"$in": parent_ids_list}})
        
        if not results['documents']:
            return jsonify({
                "error": "No data available matching the provided Parent IDs"
            }), 404
        
        retrieved_documents = [
            {"document": doc, "metadata": meta}
            for doc, meta in zip(results['documents'], results['metadatas'])
        ]

        return jsonify({
            "parent_ids": parent_ids_list,
            "retrieved_documents": retrieved_documents,
            "success": "Data has been retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/delete_by_parent_id', methods=['GET'])
def delete_by_parent_id():
    parent_ids = request.args.get('parent_id')
   
    if not parent_ids:
        return jsonify({"error": "parent_id is required"}), 400
    
    parent_ids_list = parent_ids.split(',')
    
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="assessment")

        # Retrieve documents matching the parent IDs
        results = db_manager.get_documents(
            collection,
            where={"parent_id": {"$in": parent_ids_list}}
        )

        if not results['documents']:
            return jsonify({
                "error": "No data found matching the provided Parent IDs"
            }), 404

        # Extract document IDs
        document_ids = results['ids']

        # Delete documents by their IDs
        delete_result = db_manager.delete_documents(
            collection,
            ids=document_ids
        )

        return jsonify({
            "success": "Book has been deleted successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


    
@main.route('/get_all_parent_ids_metadata', methods=['GET'])
def get_all_parent_ids_metadata():
    try:
        user_id = request.args.get('user_id')
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="assessment")
        results = db_manager.get_documents(collection, include=["metadatas"], where={"user_id": {"$eq": user_id}})
        sorted_metadatas = sorted(
            results['metadatas'], 
            key=lambda meta: meta.get('parent_id', ''),  # Use created_at for sorting, fallback to empty string
            reverse=True  # Descending order
        )
        parent_ids_metadata = {}
        for meta in sorted_metadatas:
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
    

@main.route('/get-data', methods=['GET'])
def get_array_data():
    try:
        db_manager = ChromaDBManager()
        syllabus_collection = db_manager.get_or_create_collection(name="syllabus")
        syllabus_results = db_manager.get_documents(syllabus_collection, include=["documents", "metadatas"])
        syllabus_data = {
            syllabus_results['ids'][i]: syllabus_results['documents'][i]
            for i in range(len(syllabus_results['documents']))
        }
        school_collection = db_manager.get_or_create_collection(name="school")
        school_results = db_manager.get_documents(school_collection, include=["documents", "metadatas"])
        school_data = {
            school_results['ids'][i]: school_results['documents'][i]
            for i in range(len(school_results['documents']))
        }
        subject_collection = db_manager.get_or_create_collection(name="subject")
        subject_results = db_manager.get_documents(subject_collection, include=["documents", "metadatas"])
        subject_data = {
            subject_results['ids'][i]: subject_results['documents'][i]
            for i in range(len(subject_results['documents']))
        }
        chapter_collection = db_manager.get_or_create_collection(name="chapter")
        chapter_results = db_manager.get_documents(chapter_collection, include=["documents", "metadatas"])
        chapter_data = {
            chapter_results['ids'][i]: chapter_results['documents'][i]
            for i in range(len(chapter_results['documents']))
        }
        data = {
            'syllabus':syllabus_data,
            'school':school_data,
            'subjects':subject_data,
            'chapter':chapter_data,
            'class':list(range(1, 11))
        }

        return jsonify({
            "data": data,
            "success": "Data Retrieved"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500



# Syllabus APIS

@main.route('/syllabus', methods=['GET'])
def syllabus():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="syllabus")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # if not results['documents']:
        #     return jsonify({"error": "No syllabuses found"}), 404
        
        syllabus_data = {
            results['ids'][i]: results['documents'][i]
            for i in range(len(results['documents']))
        }

        return jsonify({
            "syllabus": syllabus_data,
            "success": "Syllabus Retrieved"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@main.route('/syllabus/create', methods=['POST'])
def create_syllabus():
    name = request.json.get('name')  
    if not name:
        return jsonify({"error": "Name is required"}), 400 

    try:
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="syllabus")
        embeddings = [[0.0] * 768]  # Placeholder for embeddings i.e 768 dimensions
        syllabus_id = str(uuid.uuid4())  #  unique ID generation
        
        # creation
        db_manager.add_documents(
            collection=collection,
            documents=[name], 
            ids=[syllabus_id],  
            embeddings=embeddings,  
            metadatas=[{"id": syllabus_id, "name": name}]
        )
        
        return jsonify({
            "id": syllabus_id,
            "name": name,
            "success": "Syllabus Created Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    


@main.route('/syllabus/edit', methods=['GET'])
def edit_syllabus():
    syllabus_id = request.args.get('id')  

    if not syllabus_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="syllabus")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        if syllabus_id not in results['ids']:
            return jsonify({"error": "Syllabus not found"}), 404
        index = results['ids'].index(syllabus_id)
        syllabus_name = results['documents'][index]

        return jsonify({
            "data": {
                "id": syllabus_id,
                "name": syllabus_name,
            },
            "success": "Syllabus retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@main.route('/syllabus/view', methods=['GET'])
def view_syllabus():
    syllabus_id = request.args.get('id')  

    if not syllabus_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="syllabus")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        if syllabus_id not in results['ids']:
            return jsonify({"error": "Syllabus not found"}), 404
        index = results['ids'].index(syllabus_id)
        syllabus_name = results['documents'][index]

        return jsonify({
            "data": {
                "id": syllabus_id,
                "name": syllabus_name,
            },
            "success": "Syllabus retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@main.route('/syllabus/delete', methods=['DELETE'])
def delete_syllabus():
    syllabus_id = request.args.get('id') 

    if not syllabus_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="syllabus")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        syllabus_metadata = next((meta for meta in results['metadatas'] if meta.get('id') == syllabus_id), None)

        if not syllabus_metadata:
            return jsonify({"error": "Syllabus not found"}), 404

        # using id delete syllabus
        db_manager.delete_documents(collection, ids=[syllabus_id])

        return jsonify({
            "data": {
                "id": syllabus_id,
                "message": "Syllabus Deleted Successfully"
            },
            "success": "Syllabus Deleted Duccessfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/syllabus/delete/all', methods=['DELETE'])
def delete_all_syllabuses():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="syllabus")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # get docs and metadata
        # if not results['documents'] or not results['metadatas']:
        #     return jsonify({"error": "No syllabuses found"}), 404
        syllabus_ids = results['ids'] 
        
        # Delete all syllabuses by their IDs
        db_manager.delete_documents(collection, ids=syllabus_ids)

        return jsonify({
            "success": f"All syllabuses Deleted Successfully. Total deleted: {len(syllabus_ids)}"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/syllabus/update', methods=['PUT'])
def update_syllabus():
    syllabus_id = request.json.get('id')
    new_name = request.json.get('name')

    if not syllabus_id:
        return jsonify({"error": "ID is required"}), 400
    
    if not new_name:
        return jsonify({"error": "Name is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="syllabus")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        documents = results.get('documents', [])
        metadatas = results.get('metadatas', [])
        syllabus = None
        for metadata in metadatas:
            if metadata.get('id') == syllabus_id:
                syllabus = metadata
                break
        
        if syllabus is None:
            return jsonify({"error": "Syllabus not found"}), 404
        
        index = metadatas.index(syllabus)
        documents[index] = new_name
        metadatas[index] = {"name": new_name}

        # 768-dimensional embeddings
        embedding_function = SentenceTransformer("paraphrase-mpnet-base-v2")  
        new_embedding = embedding_function.encode(new_name).tolist()  
        db_manager.update_documents(
            collection=collection,
            documents=[new_name], 
            ids=[syllabus_id],  
            embeddings=[new_embedding],  
            metadatas=[{"name": new_name}]  
        )

        return jsonify({
            "data": {
                "id": syllabus_id,
                "name": new_name
            },
            "success": "Syllabus Updated Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# School APIS

@main.route('/school', methods=['GET'])
def school():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="school")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # if not results['documents']:
        #     return jsonify({"error": "No school found"}), 404
        
        school_data = {
            results['ids'][i]: results['documents'][i]
            for i in range(len(results['documents']))
        }

        return jsonify({
            "school": school_data,
            "success": "School Retrieved"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@main.route('/school/create', methods=['POST'])
def create_school():
    name = request.json.get('name')  
    if not name:
        return jsonify({"error": "Name is required"}), 400 

    try:
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="school")
        embeddings = [[0.0] * 768]  # Placeholder for embeddings i.e 768 dimensions
        school_id = str(uuid.uuid4())  #  unique ID generation
        
        # creation
        db_manager.add_documents(
            collection=collection,
            documents=[name], 
            ids=[school_id],  
            embeddings=embeddings,  
            metadatas=[{"id": school_id, "name": name}]
        )
        
        return jsonify({
            "id": school_id,
            "name": name,
            "success": "School Created Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    


@main.route('/school/edit', methods=['GET'])
def edit_school():
    school_id = request.args.get('id')  

    if not school_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="school")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        if school_id not in results['ids']:
            return jsonify({"error": "School not found"}), 404
        index = results['ids'].index(school_id)
        school_name = results['documents'][index]

        return jsonify({
            "data": {
                "id": school_id,
                "name": school_name,
            },
            "success": "School retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@main.route('/school/view', methods=['GET'])
def view_school():
    school_id = request.args.get('id')  

    if not school_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="school")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        if school_id not in results['ids']:
            return jsonify({"error": "School not found"}), 404
        index = results['ids'].index(school_id)
        school_name = results['documents'][index]

        return jsonify({
            "data": {
                "id": school_id,
                "name": school_name,
            },
            "success": "School retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@main.route('/school/delete', methods=['DELETE'])
def delete_school():
    school_id = request.args.get('id') 

    if not school_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="school")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        school_metadata = next((meta for meta in results['metadatas'] if meta.get('id') == school_id), None)

        if not school_metadata:
            return jsonify({"error": "School not found"}), 404

        # using id delete school
        db_manager.delete_documents(collection, ids=[school_id])

        return jsonify({
            "data": {
                "id": school_id,
                "message": "School Deleted Successfully"
            },
            "success": "School Deleted Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/school/delete/all', methods=['DELETE'])
def delete_all_schools():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="school")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # get docs and metadata
        # if not results['documents'] or not results['metadatas']:
        #     return jsonify({"error": "No Schools found"}), 404
        school_ids = results['ids'] 
        
        # Delete all schooles by their IDs
        db_manager.delete_documents(collection, ids=school_ids)

        return jsonify({
            "success": f"All Schools Deleted Successfully. Total deleted: {len(school_ids)}"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/school/update', methods=['PUT'])
def update_school():
    school_id = request.json.get('id')
    new_name = request.json.get('name')

    if not school_id:
        return jsonify({"error": "ID is required"}), 400
    
    if not new_name:
        return jsonify({"error": "Name is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="school")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        documents = results.get('documents', [])
        metadatas = results.get('metadatas', [])
        school = None
        for metadata in metadatas:
            if metadata.get('id') == school_id:
                school = metadata
                break
        
        if school is None:
            return jsonify({"error": "School not found"}), 404
        
        index = metadatas.index(school)
        documents[index] = new_name
        metadatas[index] = {"name": new_name}

        # 768-dimensional embeddings
        embedding_function = SentenceTransformer("paraphrase-mpnet-base-v2")  
        new_embedding = embedding_function.encode(new_name).tolist()  
        db_manager.update_documents(
            collection=collection,
            documents=[new_name], 
            ids=[school_id],  
            embeddings=[new_embedding],  
            metadatas=[{"name": new_name}]  
        )

        return jsonify({
            "data": {
                "id": school_id,
                "name": new_name
            },
            "success": "School Updated Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# SUBJECT API

@main.route('/subject', methods=['GET'])
def subject():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="subject")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # if not results['documents']:
        #     return jsonify({"error": "No subject found"}), 404
        
        subject_data = {
            results['ids'][i]: results['documents'][i]
            for i in range(len(results['documents']))
        }

        return jsonify({
            "subject": subject_data,
            "success": "subject Retrieved"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@main.route('/subject/create', methods=['POST'])
def create_subject():
    name = request.json.get('name')  
    if not name:
        return jsonify({"error": "Name is required"}), 400 

    try:
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="subject")
        embeddings = [[0.0] * 768]  # Placeholder for embeddings i.e 768 dimensions
        subject_id = str(uuid.uuid4())  #  unique ID generation
        
        # creation
        db_manager.add_documents(
            collection=collection,
            documents=[name], 
            ids=[subject_id],  
            embeddings=embeddings,  
            metadatas=[{"id": subject_id, "name": name}]
        )
        
        return jsonify({
            "id": subject_id,
            "name": name,
            "success": "Subject Created Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    


@main.route('/subject/edit', methods=['GET'])
def edit_subject():
    subject_id = request.args.get('id')  

    if not subject_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="subject")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        if subject_id not in results['ids']:
            return jsonify({"error": "Subject not found"}), 404
        index = results['ids'].index(subject_id)
        subject_name = results['documents'][index]

        return jsonify({
            "data": {
                "id": subject_id,
                "name": subject_name,
            },
            "success": "Subject retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@main.route('/subject/view', methods=['GET'])
def view_subject():
    subject_id = request.args.get('id')  

    if not subject_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="subject")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        if subject_id not in results['ids']:
            return jsonify({"error": "Subject not found"}), 404
        index = results['ids'].index(subject_id)
        subject_name = results['documents'][index]

        return jsonify({
            "data": {
                "id": subject_id,
                "name": subject_name,
            },
            "success": "Subject retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@main.route('/subject/delete', methods=['DELETE'])
def delete_subject():
    subject_id = request.args.get('id') 

    if not subject_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="subject")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        subject_metadata = next((meta for meta in results['metadatas'] if meta.get('id') == subject_id), None)

        if not subject_metadata:
            return jsonify({"error": "Subject not found"}), 404

        # using id delete subject
        db_manager.delete_documents(collection, ids=[subject_id])

        return jsonify({
            "data": {
                "id": subject_id,
                "message": "Subject Deleted Successfully"
            },
            "success": "Subject Deleted Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/subject/delete/all', methods=['DELETE'])
def delete_all_subjects():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="subject")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # get docs and metadata
        # if not results['documents'] or not results['metadatas']:
        #     return jsonify({"error": "No Subject found"}), 404
        subject_ids = results['ids'] 
        
        # Delete all subjectes by their IDs
        db_manager.delete_documents(collection, ids=subject_ids)

        return jsonify({
            "success": f"All Subject Deleted Successfully. Total deleted: {len(subject_ids)}"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/subject/update', methods=['PUT'])
def update_subject():
    subject_id = request.json.get('id')
    new_name = request.json.get('name')

    if not subject_id:
        return jsonify({"error": "ID is required"}), 400
    
    if not new_name:
        return jsonify({"error": "Name is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="subject")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        documents = results.get('documents', [])
        metadatas = results.get('metadatas', [])
        subject = None
        for metadata in metadatas:
            if metadata.get('id') == subject_id:
                subject = metadata
                break
        
        if subject is None:
            return jsonify({"error": "Subject not found"}), 404
        
        index = metadatas.index(subject)
        documents[index] = new_name
        metadatas[index] = {"name": new_name}

        # 768-dimensional embeddings
        embedding_function = SentenceTransformer("paraphrase-mpnet-base-v2")  
        new_embedding = embedding_function.encode(new_name).tolist()  
        db_manager.update_documents(
            collection=collection,
            documents=[new_name], 
            ids=[subject_id],  
            embeddings=[new_embedding],  
            metadatas=[{"name": new_name}]  
        )

        return jsonify({
            "data": {
                "id": subject_id,
                "name": new_name
            },
            "success": "Subject Updated Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

# CHAPTERS APIS

@main.route('/chapter', methods=['GET'])
def chapter():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="chapter")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # if not results['documents']:
        #     return jsonify({"error": "No Chapter found"}), 404
        
        chapter_data = {
            results['ids'][i]: results['documents'][i]
            for i in range(len(results['documents']))
        }

        return jsonify({
            "chapter": chapter_data,
            "success": "Chapter Retrieved"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@main.route('/chapter/create', methods=['POST'])
def create_chapter():
    name = request.json.get('name')  
    if not name:
        return jsonify({"error": "Name is required"}), 400 

    try:
        db_manager = ChromaDBManager(persist_directory="/home/qt-dev/Projects/db")
        collection = db_manager.get_or_create_collection(name="chapter")
        embeddings = [[0.0] * 768]  # Placeholder for embeddings i.e 768 dimensions
        chapter_id = str(uuid.uuid4())  #  unique ID generation
        
        # creation
        db_manager.add_documents(
            collection=collection,
            documents=[name], 
            ids=[chapter_id],  
            embeddings=embeddings,  
            metadatas=[{"id": chapter_id, "name": name}]
        )
        
        return jsonify({
            "id": chapter_id,
            "name": name,
            "success": "Chapter Created Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    


@main.route('/chapter/edit', methods=['GET'])
def edit_chapter():
    chapter_id = request.args.get('id')  

    if not chapter_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="chapter")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        if chapter_id not in results['ids']:
            return jsonify({"error": "chapter not found"}), 404
        index = results['ids'].index(chapter_id)
        chapter_name = results['documents'][index]

        return jsonify({
            "data": {
                "id": chapter_id,
                "name": chapter_name,
            },
            "success": "Chapter retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@main.route('/chapter/view', methods=['GET'])
def view_chapter():
    chapter_id = request.args.get('id')  

    if not chapter_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="chapter")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        if chapter_id not in results['ids']:
            return jsonify({"error": "Chapter not found"}), 404
        index = results['ids'].index(chapter_id)
        chapter_name = results['documents'][index]

        return jsonify({
            "data": {
                "id": chapter_id,
                "name": chapter_name,
            },
            "success": "Chapter retrieved successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@main.route('/chapter/delete', methods=['DELETE'])
def delete_chapter():
    chapter_id = request.args.get('id') 

    if not chapter_id:
        return jsonify({"error": "ID is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="chapter")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        chapter_metadata = next((meta for meta in results['metadatas'] if meta.get('id') == chapter_id), None)

        if not chapter_metadata:
            return jsonify({"error": "Chapter not found"}), 404

        # using id delete chapter
        db_manager.delete_documents(collection, ids=[chapter_id])

        return jsonify({
            "data": {
                "id": chapter_id,
                "message": "Chapter Deleted Successfully"
            },
            "success": "Chapter Deleted Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/chapter/delete/all', methods=['DELETE'])
def delete_all_chapters():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="chapter")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # get docs and metadata
        # if not results['documents'] or not results['metadatas']:
        #     return jsonify({"error": "No Chapter found"}), 404
        chapter_ids = results['ids'] 
        
        # Delete all chapteres by their IDs
        db_manager.delete_documents(collection, ids=chapter_ids)

        return jsonify({
            "success": f"All Chapters Deleted Successfully. Total deleted: {len(chapter_ids)}"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@main.route('/chapter/update', methods=['PUT'])
def update_chapter():
    chapter_id = request.json.get('id')
    new_name = request.json.get('name')

    if not chapter_id:
        return jsonify({"error": "ID is required"}), 400
    
    if not new_name:
        return jsonify({"error": "Name is required"}), 400

    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="chapter")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])
        documents = results.get('documents', [])
        metadatas = results.get('metadatas', [])
        chapter = None
        for metadata in metadatas:
            if metadata.get('id') == chapter_id:
                chapter = metadata
                break
        
        if chapter is None:
            return jsonify({"error": "Chapter not found"}), 404
        
        index = metadatas.index(chapter)
        documents[index] = new_name
        metadatas[index] = {"name": new_name}

        # 768-dimensional embeddings
        embedding_function = SentenceTransformer("paraphrase-mpnet-base-v2")  
        new_embedding = embedding_function.encode(new_name).tolist()  
        db_manager.update_documents(
            collection=collection,
            documents=[new_name], 
            ids=[chapter_id],  
            embeddings=[new_embedding],  
            metadatas=[{"name": new_name}]  
        )

        return jsonify({
            "data": {
                "id": chapter_id,
                "name": new_name
            },
            "success": "Chapter Updated Successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    


    
@main.route('/assessment/clear_collection', methods=['GET'])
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






