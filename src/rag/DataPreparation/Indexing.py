from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from dotenv import load_dotenv
from FileReader import read_multiple_pdfs
from pathlib import Path

load_dotenv()  # Load environment variables from .env file

embeddings = OpenAIEmbeddings(
    model="text-embedding-3-large",
    dimensions=1024, 
)
vector_store = InMemoryVectorStore(embedding=embeddings)

PDF_DIR = Path(__file__).resolve().parent.parent / "pdfs"
DOC_PATHS = [
    str(PDF_DIR / "1.pdf"),
    str(PDF_DIR / "2.pdf"),
    str(PDF_DIR / "3.pdf"),
    str(PDF_DIR / "4.pdf"),
]

docs = read_multiple_pdfs(DOC_PATHS)

text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
all_splits= text_splitter.split_documents(docs)

print(f"Total documents read: {len(docs)}")
print(f"Total splits created: {len(all_splits)}")
vector_store.add_documents(all_splits)
print(f"Total documents in vector store: {len(vector_store)}")
print(f"Indexed length: {len(all_splits)}")