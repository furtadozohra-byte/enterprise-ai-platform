import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
import os
from src.config import CHROMA_PERSIST_DIR

client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
collection = client.get_or_create_collection(
    name="enterprise_docs",
    metadata={"hnsw:space": "cosine"}
)

def ingest_documents(directory: str = "./data/documents"):
    """Load, chunk and embed documents into ChromaDB."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    
    docs = []
    for filename in os.listdir(directory):
        if filename.endswith(".txt"):
            with open(f"{directory}/{filename}") as f:
                content = f.read()
                chunks = splitter.split_text(content)
                for i, chunk in enumerate(chunks):
                    docs.append({"id": f"{filename}_{i}", "text": chunk})
    
    if docs:
        collection.add(
            documents=[d["text"] for d in docs],
            ids=[d["id"] for d in docs]
        )
        print(f"Ingested {len(docs)} chunks into ChromaDB")
    return len(docs)

def retrieve(query: str, n_results: int = 3) -> list:
    """Semantic search over ingested documents."""
    results = collection.query(query_texts=[query], n_results=n_results)
    return results["documents"][0] if results["documents"] else []

if __name__ == "__main__":
    os.makedirs("./data/documents", exist_ok=True)
    with open("./data/documents/sample.txt", "w") as f:
        f.write("""Enterprise AI governance requires robust frameworks for managing 
        risk across multiple jurisdictions. Key considerations include data privacy, 
        model transparency, audit trails, and human oversight mechanisms. 
        M&A transactions involving AI assets require due diligence on training data, 
        model performance, regulatory compliance, and ethical guidelines.""")
    
    count = ingest_documents()
    results = retrieve("What are the key considerations for AI governance?")
    print(f"\nRAG Pipeline operational. Retrieved {len(results)} chunks:")
    for r in results:
        print(f"- {r[:100]}...")
