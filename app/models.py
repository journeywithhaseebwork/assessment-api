import os
import chromadb
import logging
from chromadb.utils import embedding_functions
from sentence_transformers import SentenceTransformer
from chromadb.config import Settings


# Configure logging
logging.basicConfig(level=logging.ERROR, filename='chroma_db_errors.log', 
                    format='%(asctime)s - %(levelname)s - %(message)s')

class ChromaDBManager:
    def __init__(self, persist_directory="/app/db/"):
        self.settings = Settings(persist_directory=persist_directory)
        self.client = None
        try:
            # Attempt to connect to ChromaDB
            self.client = chromadb.HttpClient(host='http://chroma', port=8000, settings=self.settings)
        except Exception as e:
            # Log the error if the connection fails
            logging.error("Failed to connect to ChromaDB: %s", str(e))
            print("Error: Unable to connect to ChromaDB. Check chroma_db_errors.log for details.")

        self.embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
        self.embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

    def create_collection(self, name):
        return self.client.create_collection(name=name, embedding_function=self.embedding_function)

    def get_collection(self, name):
        return self.client.get_collection(name=name, embedding_function=self.embedding_function)
    
    def delete_collection(self, name):
        self.client.delete_collection(name=name)
    
    def add_documents(self, collection, documents, ids, embeddings=None, metadatas=None):
        if embeddings:
            embeddings = [emb.tolist() if hasattr(emb, 'tolist') else emb for emb in embeddings]
        collection.add(documents=documents, ids=ids, embeddings=embeddings, metadatas=metadatas)
    
    def query_collection(self, collection, query_texts=None, query_embeddings=None, n_results=10, where=None, where_document=None):
        return collection.query(query_texts=query_texts, query_embeddings=query_embeddings, n_results=n_results, where=where, where_document=where_document)
    
    def query_by_metadata(self, collection, metadata, query_texts):
        where_clause = {key: {"$eq": value} for key, value in metadata.items()}
        
        results = collection.query(
            query_texts=query_texts,
            where=where_clause,
            n_results=10,
            include=["documents", "metadatas"]
        )
        return results
    def get_documents(self, collection, ids=None, include=None, where=None):
        if include is None:
            include = ["documents", "metadatas"]
        return collection.get(ids=ids, include=include, where=where)
    
    def get_or_create_collection(self, name):
        try:
            collection = self.client.get_collection(name=name)
        except Exception:
            collection = self.client.create_collection(name=name, embedding_function=self.embedding_function)
        return collection

    def update_documents(self, collection, ids, embeddings=None, metadatas=None, documents=None):
        collection.update(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=documents)
    
    def upsert_documents(self, collection, ids, embeddings=None, metadatas=None, documents=None):
        collection.upsert(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=documents)
    
    def delete_documents(self, collection, ids, where=None):
        collection.delete(ids=ids, where=where)
    
    def add_documents_from_directory(self, collection, directory_path):
        documents = []
        ids = []
        metadatas = []
        for filename in os.listdir(directory_path):
            file_path = os.path.join(directory_path, filename)
            if os.path.isfile(file_path):
                try:
                    with open(file_path, 'r', encoding='utf-8') as file:
                        documents.append(file.read())
                except UnicodeDecodeError:
                    try:
                        with open(file_path, 'r', encoding='latin-1') as file:
                            documents.append(file.read())
                    except UnicodeDecodeError:
                        print(f"Error reading {filename}: not a UTF-8 or Latin-1 encoded file.")
                        continue
                ids.append(filename)
                metadata = {
                    'grade': "Grade X",
                    'subject': "Subject X",
                    'school': "School X",
                    'syllabus': "Syllabus X",
                    'chapter': "Chapter X",
                    'assessment_type': "Type X",
                    'difficulty_level': "Level X",
                    'uploaded_pdf': filename
                }
                metadatas.append(metadata)

        embeddings = [self.embedding_model.encode(doc) for doc in documents]
        embeddings = [embedding.tolist() if hasattr(embedding, 'tolist') else embedding for embedding in embeddings]
        self.add_documents(collection, documents, ids, embeddings=embeddings, metadatas=metadatas)