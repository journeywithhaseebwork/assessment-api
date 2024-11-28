import requests
from dotenv import load_dotenv
from flask import Flask
import os

load_dotenv()

app = Flask(__name__)
app.config['MODEL_API'] = os.getenv('MODEL_API')

def make_request(prompt):
    url = app.config['MODEL_API']
    if not url:
        return "Error: MODEL_API URL is not set in the environment variables."
    data = {
        "model": "llama3.1",  # Options: llama3.1, llama3.2, phi3.5, mixtral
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
            return f"Error: {response.status_code}, text:{response.text}, url:{url}, data:{data}"
    except requests.exceptions.RequestException as e:
        return f"Request failed: {str(e)}"
