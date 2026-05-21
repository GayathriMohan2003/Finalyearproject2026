import json
import os
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROCESSED_FOLDER = os.path.join(BASE_DIR, "..", "processed")
FAISS_FOLDER = os.path.join(BASE_DIR, "..", "faiss_db")

os.makedirs(FAISS_FOLDER, exist_ok=True)

print("🧠 Loading embedding model...")
model = SentenceTransformer("all-MiniLM-L6-v2")

for file in os.listdir(PROCESSED_FOLDER):
    if not file.endswith(".json"):
        continue

    dataset = file.replace(".json", "")
    print(f"\n📄 Building FAISS for {dataset}")

    with open(os.path.join(PROCESSED_FOLDER, file), "r", encoding="utf-8") as f:
        data = json.load(f)

    documents = data.get("documents", [])
    metadata = data.get("metadata", [])

    # ✅ FIX: Skip empty datasets
    if not documents:
        print(f"⚠️ Skipping {dataset} (no documents found)")
        continue

    embeddings = model.encode(documents, show_progress_bar=True)
    embeddings = np.array(embeddings).astype("float32")

    index = faiss.IndexFlatL2(embeddings.shape[1])
    index.add(embeddings)

    faiss.write_index(index, os.path.join(FAISS_FOLDER, f"{dataset}.index"))

    with open(os.path.join(FAISS_FOLDER, f"{dataset}_meta.json"), "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    print(f"✅ Saved FAISS → {dataset}")
