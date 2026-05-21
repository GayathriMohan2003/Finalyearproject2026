# Appendix: Source Code Highlights (Sequential Lifecycle)

This appendix captures the critical implementation logic of the **Legal Aid Chatbot (RAMP²)**, presented in the exact sequence they occur—from initial data ingestion to runtime execution and performance evaluation.

---

## 1. Data Preprocessing Pipeline
The `prepare_data.py` script standardizes raw JSON datasets (laws, NGOs, lawyers) into a uniform format for embedding.

```python
# Configuration for translating JSON items into searchable text
DATASET_CONFIG = {
    "legal_sections": {
        "key": "legal",
        "text": lambda x: f"Section {x.get('section','')}: {x.get('title','')} - {x.get('description','')}"
    },
    "lawyers": {
        "key": "lawyers",
        "text": lambda x: f"Lawyer {x.get('name','')} in {x.get('location','')}. Phone: {x.get('mobile','')}"
    }
}

# Standard processing loop
for name, cfg in DATASET_CONFIG.items():
    # ... file loading logic ...
    documents = []
    for item in data_list:
        text = cfg["text"](item)
        if isinstance(text, str) and text.strip():
            documents.append(text)
            metadata.append(item)
    # Save as standardized JSON
```

## 2. Vector Database Construction (FAISS)
The `build_faiss.py` script converts the processed text into searchable vector indices using the `all-MiniLM-L6-v2` model.

```python
# Generate sentence embeddings for the documents
embeddings = model.encode(documents, show_progress_bar=True)
embeddings = np.array(embeddings).astype("float32")

# Build a FlatL2 FAISS index for high-speed similarity search
index = faiss.IndexFlatL2(embeddings.shape[1])
index.add(embeddings)

# Persist both the binary index and its metadata
faiss.write_index(index, os.path.join(FAISS_FOLDER, f"{dataset}.index"))
with open(os.path.join(FAISS_FOLDER, f"{dataset}_meta.json"), "w") as f:
    json.dump(metadata, f)
```

## 3. Input Safety & PII Redaction
At runtime, the `content_safety.py` module sanitizes user input by redacting PII and checking for harmful content before any processing by the AI.

```python
def redact_pii(self, text: str, mode: str = 'mask'):
    """Detects and redacts PII like phone numbers or emails for privacy protection"""
    pii_detections = self.detect_pii(text)
    redacted_text = text
    for pii_type, matches in pii_detections.items():
        for match in matches:
            redacted_text = redacted_text.replace(match, f"[REDACTED_{pii_type.upper()}]")
    return redacted_text

def detect_self_harm(self, text: str):
    """Detects crisis keywords and returns severity score"""
    matches = [word for word in crisis_keywords if word in text.lower()]
    is_detected = len(matches) > 0
    severity = min(len(matches) * 1.5, 10.0) if is_detected else 0.0
    return is_detected, severity, matches
```

## 4. Semantic Intent Classification
The `chatbot.py` module identifies the user's intent using keyword matching for emergencies, followed by a FAISS-based semantic lookup.

```python
def detect_intent(user_msg):
    """Classifies user intent using hybrid keyword + vector search"""
    # 1. Keyword Overrides (Emergencies)
    if word_match("emergency|kill|suicide|danger", user_msg.lower()):
        return "emergency_threat"

    # 2. Semantic Fallback (FAISS search on intent examples)
    index, meta = indexes.get("intent_classification", (None, []))
    query_emb = model.encode([user_msg]).astype("float32")
    D, I = index.search(query_emb, 1)
    
    if I[0][0] < len(meta):
        return meta[I[0][0]].get("label", "general_query")
    return "general_query"
```

## 5. Metadata-Driven Retrieval (RAG Search)
The system retrieves relevant legal context from the specific dataset corresponding to the detected intent.

```python
def search_faiss(index_name, query, top_k=2):
    """Retrieve the most relevant context from a specific FAISS index"""
    index, meta = indexes.get(index_name, (None, []))
    query_emb = model.encode([query]).astype("float32")
    D, I = index.search(query_emb, top_k)
    return [meta[idx] for idx in I[0] if idx < len(meta)]
```

## 6. Empathetic LLM Response Generation
Llama 3.2 uses the retrieved context and user situation to formulate a compassionate and legally accurate response.

```python
def generate_legal_advice_llm(user_story, legal_data):
    """Constructs a RAG prompt and calls the LLM"""
    context = "\n".join([f"- {i['section']}: {i['title']}" for i in legal_data])
    prompt = f"User: {user_story}\nLegal Context: {context}\nInstruction: Provide compassionate advice."
    return call_ollama(prompt, temperature=0.7)
```

## 7. Secure Asset & Evidence Storage
Users can upload evidence securely; the `SecureVault` encrypts these files using AES-256 (Fernet) before persistent storage.

```python
def store_evidence(self, session_id: str, file_data: bytes, original_filename: str) -> Dict:
    """Encrypts and stores evidence with SHA-256 integrity check"""
    # 1. Generate secure ID and encrypt data
    file_id = self.encryption.generate_secure_filename()
    encrypted_data = self.encryption.encrypt_file(file_data)
    
    # 2. Save encrypted payload and metadata
    with open(f"{file_id}.enc", 'wb') as f: f.write(encrypted_data)
    metadata = {
        'file_id': file_id,
        'session_id_hash': hashlib.sha256(session_id.encode()).hexdigest()[:16],
        'original_hash': hashlib.sha256(file_data).hexdigest()
    }
    return {'success': True, 'file_id': file_id}
```

## 8. Automated Performance Evaluation
Finally, the `evaluate_accuracy.py` script calculates metrics like precision and recall by testing the intent system against a labeled dataset.

```python
def evaluate_accuracy(y_true, y_pred):
    """Calculates precision, recall, and F1-score for the intent engine"""
    total = len(y_true)
    correct = sum(1 for gt, pr in zip(y_true, y_pred) if gt == pr)
    
    # Per-class metrics
    for cls in set(y_true):
        tp = sum(1 for gt, pr in zip(y_true, y_pred) if gt == cls and pr == cls)
        fp = sum(1 for gt, pr in zip(y_true, y_pred) if gt != cls and pr == cls)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        # ... logic for Recall and F1 ...
    return correct / total
```

---

## 📊 End-to-End System Flow

```mermaid
graph TD
    A[Raw Datasets] --> B[Preprocessing & Indexing]
    B --> C[(FAISS Vector Store)]
    
    User[User Query] --> D[Safety & PII Redaction]
    D --> E[Intent Classification]
    E --> F[Contextual Search]
    C -. Retrieval .-> F
    F --> G[Llama 3.2 Generator]
    G --> UI[Empathetic Response]
    
    User -- Upload --> H[Secure Evidence Vault]
    H -- AES Encrypt --> Storage[(Encrypted Disk)]
    
    PA[Accuracy Engine] -- Validation --> E
```
