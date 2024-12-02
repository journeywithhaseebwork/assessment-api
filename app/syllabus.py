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
school_blueprint  = Blueprint('syllabus', __name__)
# Syllabus APIS

@syllabus.route('/syllabus', methods=['GET'])
def syllabus():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="syllabus")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        if not results['documents']:
            return jsonify({"error": "No syllabuses found"}), 404
        
        syllabus_data = {
            results['ids'][i]: {"name": results['documents'][i]}
            for i in range(len(results['documents']))
        }

        return jsonify({
            "syllabus": syllabus_data,
            "success": "Syllabus Retrieved"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@syllabus.route('/syllabus/create', methods=['POST'])
def create_syllabus():
    name = request.form.get('name')  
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

    


@syllabus.route('/syllabus/edit', methods=['GET'])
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

@syllabus.route('/syllabus/view', methods=['GET'])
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

@syllabus.route('/syllabus/delete', methods=['DELETE'])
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
                "message": "Syllabus deleted successfully"
            },
            "success": "Syllabus deleted successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@syllabus.route('/syllabus/delete/all', methods=['DELETE'])
def delete_all_syllabuses():
    try:
        db_manager = ChromaDBManager()
        collection = db_manager.get_or_create_collection(name="syllabus")
        results = db_manager.get_documents(collection, include=["documents", "metadatas"])

        # get docs and metadata
        if not results['documents'] or not results['metadatas']:
            return jsonify({"error": "No syllabuses found"}), 404
        syllabus_ids = results['ids'] 
        
        # Delete all syllabuses by their IDs
        db_manager.delete_documents(collection, ids=syllabus_ids)

        return jsonify({
            "success": f"All syllabuses deleted successfully. Total deleted: {len(syllabus_ids)}"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@syllabus.route('/syllabus/update', methods=['PUT'])
def update_syllabus():
    syllabus_id = request.args.get('id')
    new_name = request.form.get('name')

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
            "success": "Syllabus updated successfully"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500