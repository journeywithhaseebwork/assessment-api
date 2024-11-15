# Assessment Generator API

This Flask application allows users to generate educational assessments based on specified parameters. It utilizes LangChain's ChatGroq model and ChromaDB for storage and retrieval of assessment data.

## Table of Contents
- [Installation](#installation)
  - [Prerequisites](#prerequisites)
  - [Step-by-Step Installation](#step-by-step-installation)
- [Usage](#usage)
  - [Generating Assessments](#generating-assessments)
- [API Documentation](#api-documentation)
  - [/generate Endpoint](#generate-endpoint)
- [Features](#features)

## Installation


### Prerequisites
Make sure you have the following installed:
- Python 3.10  
- Pip (Python package manager)  

### Step-by-Step Installation
1. Clone the Repository:
   ```bash
   git clone http://git.qualitextrading.com/godai/assessment-master-api.git
   cd assessment-master-api

2. Run docker command:
    1. activate docker container
    2. ```bash
        docker-compose up --build -d
    3. ```bash
        docker compose run chroma run --path /app/db

OR

Create a anaconda Environment:
2. Install Anaconda (if not installed)
First, install Anaconda on your Ubuntu system. If it's not installed, follow these instructions:

    1. Download the Anaconda installer:
    ```bash
    wget https://repo.anaconda.com/archive/Anaconda3-2024.02-Linux-x86_64.sh
    
    2. Install Anaconda: Run the installer and follow the prompts.
    ```bash
    bash Anaconda3-2024.02-Linux-x86_64.sh
    
    3. Initialize Anaconda: After installation, initialize Anaconda:
    ```bash
    source ~/.bashrc

3. Create a new Anaconda environment
Open a terminal and create a new environment with a specified Python version (optional):
    ```bash
    conda create --name myenv python=3.9
    Replace myenv with your desired environment name and 3.10 with the Python version.

4. Activate the environment:
    ```bash
    conda activate myenv

OR

Create a Virtual Environment (recommended):

1. Install python3-venv package:
    ```bash
    sudo apt update
    sudo apt install python3-venv

2. Navigate to your project directory:
    ```bash
    cd /path/to/your/project

3. Create the virtual environment:
    ```bash
    python3 -m venv env

4. Activate the virtual environment:
    ```bash
    source env/bin/activate

5. Install requirements:
    ```bash
    pip3 install -r main_requirements.txt

If the terminal gets killed during installation, use the following command:
    ```bash
    pip install --ignore-installed --no-deps --no-cache-dir -r main_requirements.txt

6. Run the Flask Application:
    ```bash
    python app/api/services.py
By default, the API will be available at http://localhost:5000.

7. Run the database:
    ```bash
    chroma run --path app/app/db 
By default, the database will be available at http://localhost:8088.
Usage
Generating Assessments
To generate an assessment, send a POST request to the /generate endpoint with the necessary parameters in JSON format.


### Example Generate Assessment Request

- First of all go to swagger endpoint then see and check all the endpoints with sample input parameters and response.
http://localhost:5000/swagger

curl -X POST http://127.0.0.1:5000/generate-assessment?user_inputs \
-H "Content-Type: application/json" \
-d '{
    "assessment_type": "mid-term",
    "extracted_text": images["sentences"], # this data comes from http://127.0.0.1:5000/extract_text?file ,
    "grade": "10",
    "subject": "Mathematics",
    "school": "XYZ High School",
    "structure": "Multiple-choice and essay questions",
    "difficulty": "Medium",
    "marks_allocation": {
        "MCQ": 50,
        "Essay": 50
    },
    "sections": [
        {
            "name": "Algebra",
            "type": "MCQ"
        },
        {
            "name": "Geometry",
            "type": "Essay"
        }
    ],
    "time_limit": "60 minutes",
    "user_message": "Please create a challenging assessment."
}'

Example Response

{
    "assessment": {
        "assessment_data": [
            "."
        ],
        "collections": {
            "documents_count": 1,
            "generated_response": "generated assesment here",
            "name": "Grade_4_2024_10_17_09_18_12_849543"
        },
        "message": "Assessment prepared successfully."
    }
}


### Example Extract Text Request

curl -X POST http://127.0.0.1:5000/extract_text \
-F "file=@/path/to/your/image.jpg" # upload single image or multiple images

Example Response

{
    "images": [
        {
            "filename": "img_3.png",
            "sentences": [
                "Extracted text from image here"
            ]
        }
    ]
}


# API Documentation

## 1. Generate Assessment API

### Endpoint
`POST /generate-assessment`

### Description
Generates an assessment based on provided user inputs and extracted text data.
http://127.0.0.1:5000/generate-assessment?user_inputs

### Method
`POST`

Request Headers
    ```bash
    Content-Type: application/json

    Parameter	Type	Description
    assessment_type	String	Type of assessment (e.g., "mid-term").
    extracted_text	Array	Sentences extracted from images (comes from /extract_text API).
    grade	String	Grade level (e.g., "10").
    subject	String	Subject of the assessment (e.g., "Mathematics").
    school	String	School name (e.g., "XYZ High School").
    structure	String	Structure of the assessment (e.g., "Multiple-choice and essay").
    difficulty	String	Difficulty level (e.g., "Medium").
    marks_allocation	Object	Marks allocated to different sections (MCQ and Essay).
    marks_allocation.MCQ	Integer	Marks allocated to MCQ section (e.g., 50).
    marks_allocation.Essay	Integer	Marks allocated to Essay section (e.g., 50).
    sections	Array	Sections included in the assessment.
    sections[].name	String	Name of the section (e.g., "Algebra").
    sections[].type	String	Type of section (e.g., "MCQ" or "Essay").
    time_limit	String	Time limit for the assessment (e.g., "60 minutes").
    user_message	String	Optional user instructions or special message.  


## 2. Extract Text API

### Endpoint
`POST /extract_text`

### Description
Extracts text from an uploaded image or multiple images.
Request URL: http://127.0.0.1:5000/extract_text

### Method
`POST`

### Request Headers
Content-Type: multipart/form-data

### Request Parameters
Parameter	Type	Description
file	File	The image file to be uploaded (single or multiple).

# Features
Assessment Generation: Automatically generate assessments based on user-defined parameters.
Storage: Store assessments in ChromaDB for easy retrieval.
