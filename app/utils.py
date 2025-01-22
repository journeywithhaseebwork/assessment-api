import json
import uuid
import logging
from datetime import datetime
from flask import Flask, request, jsonify
import pytesseract
from PIL import Image
from dotenv import load_dotenv

import requests
import docx
from pdf2image import convert_from_bytes
from werkzeug.utils import secure_filename
import os
from sentence_transformers import SentenceTransformer
from chromadb import Client
from chromadb.utils import embedding_functions
from bs4 import BeautifulSoup
from .models import ChromaDBManager

from .model_request import make_request
from .services import allowed_file, extract_text_from_image, extract_text_from_pdf, save_content_to_html

sentence_transformer_ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
chroma_client = Client()
logging.basicConfig(level=logging.INFO)

def process_files(request):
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

        db_manager = get_db_manager()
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

def get_db_manager():
    return ChromaDBManager()

def generate_assessment_prompt(user_inputs):
    # logging.info("generate_assessment_prompt")
    
    # Section details
    if 'sections' in user_inputs and user_inputs['sections']:
            sections_details = "\n".join([f"- **{name}**: {type_}" for section in user_inputs['sections'] for name, type_ in zip(section['name'], section['type'])])
    else:
        sections_details = "None provided."
    
    structure_details = []
    for structure in user_inputs['structure']:
        logging.info(user_inputs['marks_allocation'])
        for type_, num in zip(structure['type'], structure['number_of_question']):
            marks = user_inputs['marks_allocation'].get(type_, 0) 
            structure_details.append({
                'type': type_,
                'num': int(num),
                'marks': int(marks)
            })
            
#     - User Message: {user_inputs['user_message']}
#     1. Follow user's intent from User Message.
    # prompt = f"""   
    # Create a high-quality assessment based on these parameters:
    # - Module: {user_inputs['module']}
    # - Type: {user_inputs['assessment_type']}
    # - Text: {user_inputs['extracted_text']}
    # - Grade: {user_inputs['grade']}
    # - Subject: {user_inputs['subject']}
    # - Chapter: {user_inputs['chapter']}
    # - School: {user_inputs['school']}
    # - Difficulty: {user_inputs['difficulty']}
    # - Marks: {user_inputs['marks_allocation']}
    # - Sections: {sections_details}
    # - Time: {user_inputs['time_limit']}

    
    # Instructions:

    # 1. Adhere to all parameters.
    # 2. Create a complete assessment with varied question types.
    # 3. Maintain specified difficulty level.
    # 4. Allocate marks as instructed.
    # 5. Structure assessment into specified sections.
    # 6. **Do not include answers in your response.**
    # 7. Ensure the format is in HTML.
    # 8. Section Heading for each section must be bold and at center of page, there must be 1 line space before and after section heading.

    # Format the response in HTML.
    # """

    prompt = f"""
    Please create exam for grade {user_inputs['grade']} students 
    for {user_inputs['subject']} subject 
    having difficulty {user_inputs['difficulty']}
    based on the provided Text.
    The provided text is from module {user_inputs['module']} of {user_inputs['subject']} book.
    Follow user's intent from User Message i.e {user_inputs['user_message']}.
    The provided text is as follows: {user_inputs['extracted_text']}
    """
    for structure in structure_details:
        if structure['type'] == "multiple_choice_questions":
            prompt += f"""
            For Multiple Choice Questions, create {structure['num']} questions, each worth {structure['marks']} marks:
            <div class="question">
                <p><strong>Q[number]:</strong> [Question text] ({structure['marks']} marks)</p>
                <ol type="a">
                    <li>[Option A]</li>
                    <li>[Option B]</li>
                    <li>[Option C]</li>
                    <li>[Option D]</li>
                </ol>
            </div>
            """


        elif structure['type'] == "fill_in_the_blanks":
                prompt += f"""
                For Fill in the Blanks, create {structure['num']} questions, each worth {structure['marks']} marks:
                <div class="question">
                    <p><strong>Q[number]:</strong> [Question text] <strong>__________</strong> ({structure['marks']} marks)</p>
                </div>
                """


        elif structure['type'] == "match_the_column":
                prompt += f"""
                For Match the Column, create {structure['num']} questions, each worth {structure['marks']} marks:
                <div class="question">
                    <p><strong>Q[number]:</strong> Match the items in Column A with those in Column B ({structure['marks']} marks)</p>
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
    
        elif structure['type'] == "short_question_answer":
                prompt += f"""
                For Short Answer Questions, create {structure['num']} questions, each worth {structure['marks']} marks:
                <div class="short-answer-question">
                    <p><strong>Q[number]:</strong> [Question text] ({structure['marks']} marks)</p>
                    <textarea rows="4" cols="50" placeholder="Write your answer here..."></textarea>
                </div>
                """
    
        elif structure['type'] == "long_question_answer":
                prompt += f"""
                For Long Answer Questions, create {structure['num']} questions, each worth {structure['marks']} marks:
                <div class="descriptive-question">
                    <p><strong>Q[number]:</strong> [Question text] ({structure['marks']} marks)</p>
                    <textarea rows="8" cols="50" placeholder="Write your detailed answer here..."></textarea>
                </div>
                """
        
        elif structure['type'] == "true_false":
                prompt += f"""
                For True/False Questions, create {structure['num']} questions, each worth {structure['marks']} marks:
                <div class="true-false-question">
                    <p><strong>Q[number]:</strong> [Question text] ({structure['marks']} marks)</p>
                    <ol type="a">
                        <li>True</li>
                        <li>False</li>
                    </ol>
                </div>
                """
    # token_count = estimate_token_count(prompt)

    # if token_count > TOKEN_LIMIT:
    #     return "Error: Token limit exceeded for generating result."
    response = make_request(prompt)
    return response

def generate_assessments(user_inputs):
    # generate assessment and send to laravel
    try:
        generated_response = generate_assessment_prompt(user_inputs)

        if not generated_response:
            raise Exception("Failed to generate valid questions.")
        
        return jsonify({
            "assessment": {
                "message": "Assessment prepared successfully.",
                "assessment_data": generated_response
            }
        })

    except Exception as e:
        return jsonify({
            "error": str(e)
        })
