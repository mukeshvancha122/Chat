# loading the files

from pathlib import Path
from typing import List
from chromadb import Documents
from langchain_core.documents import Document
from pypdf import PdfReader


def read_pdf_text(file_path:str)->str:
    """ read and return content of the pdf file """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"File is not a PDF: {file_path}")
    pdf_reader = PdfReader(file_path)
    text_parts =[page.extract_text() or "" for page in pdf_reader.pages]
    return "\n".join(text_parts)

def read_multiple_pdfs(file_paths:List[str])-> List[Document]:
    """ read and return content of multiple pdf"""
    pdf_contents=[]
    for file_path in file_paths:
        try:
            content = read_pdf_text(file_path)
            pdf_contents.append(Document(page_content=content))
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
    return pdf_contents


# print("Reading PDF files...")
# pdf_documents = read_multiple_pdfs(DOC_PATHS)
# print(f"Finished reading PDF files. Total documents: {len(pdf_documents)}")