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
    - Module: {user_inputs['module']}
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
    # token_count = estimate_token_count(prompt)

    # if token_count > TOKEN_LIMIT:
    #     return "Error: Token limit exceeded for generating result."
    response = make_request(prompt)
    return response

def generate_assessments(user_inputs):
    try:
        file_name = "assessment_prompt.docx"
        html_file_name = "assessment_prompt.html"
        generated_response = generate_assessment_prompt(user_inputs)
        save_content_to_html(generated_response, html_file_name)
        cleaned_response = BeautifulSoup(generated_response, "html.parser").get_text()
        doc = docx.Document()
        for line in cleaned_response.splitlines():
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
        files_directory = os.path.join(working_directory, 'files')  

        if not os.path.exists(files_directory):
            os.makedirs(files_directory)
        file_path = os.path.join(files_directory, file_name)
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
        module = user_inputs["module"]
        assessment_data = []
        for i, text in enumerate(generated_response):
            document_id = f"{document_base_id}_{i + 1}"
            metadata = {
                'grade': grade,
                'subject': subject,
                'school': school,
                'module': module,
                'created_at': formatted_dateTime,
               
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
        file_url = f"download/{file_name}"
        return jsonify({
            "assessment": {
                "message": "Assessment prepared successfully.",
                "assessment_data": assessment_data,
                "collections": collection_details,
                 "file_url": file_url 
            }
        })

    except Exception as e:
        logging.error(f"Error in generate_assessments: {e}")
        return jsonify({
            "assessment": {
                "error": str(e)
            }
        })