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
school = Blueprint('school', __name__)

# School APIS
@school.route('/school', methods=['GET'])
def school():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="school")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        if not results['documents']:
            return jsonify({"error": "No school found"}), 404
        
        syllabus_data = {
            results['ids'][i]: {"name": results['documents'][i]}
            for i in range(len(results['documents']))
        }

        return jsonify({
            "school": syllabus_data,
            "success": "School Retrieved"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@school.route('/school/create', methods=['POST'])
def create_school():
    name = request.form.get('name')  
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

    


@school.route('/school/edit', methods=['GET'])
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

@school.route('/school/view', methods=['GET'])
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

@school.route('/school/delete', methods=['DELETE'])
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
                "message": "School deleted successfully"
            },
            "success": "School deleted successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@school.route('/school/delete/all', methods=['DELETE'])
def delete_all_schools():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="school")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # get docs and metadata
        if not results['documents'] or not results['metadatas']:
            return jsonify({"error": "No Schools found"}), 404
        school_ids = results['ids'] 
        
        # Delete all schooles by their IDs
        db_manager.delete_documents(collection, ids=school_ids)

        return jsonify({
            "success": f"All Schools deleted successfully. Total deleted: {len(school_ids)}"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@school.route('/school/update', methods=['PUT'])
def update_school():
    school_id = request.args.get('id')
    new_name = request.form.get('name')

    if not school_id:
        return jsonify({"error": "ID is required"}), 400
    
    if not new_name:
        return jsonify({"error": "New name is required"}), 400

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
            "success": "School updated successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500