# System Architecture: Legal Aid Chatbot (RAMP²)

This document outlines the architectural design and data flow of the Legal Aid Chatbot project, highlighting its hybrid data management and dual-model AI system.

## 1. High-Level Architecture

The system follows a standard Client-Server model with integrated AI services and local vector storage.

```mermaid
graph TD
    subgraph "Frontend (Web Interface)"
        UI["Index.html & Static Assets"]
        JS["JavaScript (Chat Logic)"]
    end

    subgraph "Backend (Flask Server)"
        API["chatbot.py (API Endpoints)"]
        SM["SafetyManager (PII Redaction)"]
        SV["SecureVault (Evidence Storage)"]
        UT["utils.py (External Scrapers)"]
    end

    subgraph "AI & Vector Layer"
        ST["SentenceTransformers (all-MiniLM-L6-v2)"]
        FAISS["FAISS DB (Vector Indices)"]
        OLLAMA["Ollama (Llama 3.2 Model)"]
    end

    subgraph "Data Storage"
        SJ["Structured Data (JSON/CSV)"]
        PD["Processed Data (Contextual)"]
    end

    subgraph "External Resources"
        Wiki["Wikipedia API"]
        LL["LiveLaw (Scraped News)"]
        OSM["OpenStreetMap (Lawyer Search)"]
    end

    %% Flow connections
    UI <--> API
    API --> SM
    SM --> ST
    ST <--> FAISS
    API <--> SV
    API <--> UT
    UT <--> External
    FAISS -.-> SJ
    API -- Prompt + Context --> OLLAMA
    OLLAMA -- Response --> API
    API -- Clean Response --> UI
```

## 2. Core Components

### 🧠 Dual Model Architecture
The project uses two distinct AI models for different purposes:
1.  **all-MiniLM-L6-v2 (Embedding Model)**:
    - **Purpose**: Converts natural language text into mathematical vectors.
    - **Usage**: Used to build and search the FAISS database to find relevant legal sections or intent matches.
2.  **Llama 3.2 (Generative Model via Ollama)**:
    - **Purpose**: Generates compassionate, human-like responses and provides specific legal advice.
    - **Usage**: Processes the "RAG" (Retrieval-Augmented Generation) prompt which combines the user's query and the retrieved legal data.

### 🛡️ Safety & Security
- **SafetyManager**: Preprocesses all user input to detect and redact Personal Identifying Information (PII) before it is processed by the AI or saved in logs.
- **SecureVault**: Manages the storage of user-uploaded evidence (photos/documents) in a secure, isolated directory (`secure_vault/`).

### 📊 Dataset Architecture
The system utilizes a **Hybrid Database** approach:
- **Structured (JSON/CSV)**: Files like `lawyers.json` and `police_stations.json` store static entity data.
- **Unstructured (Vector)**: `legal_sections.json` and `emotional_support.json` are processed into vector embeddings for semantic, meaning-based search.

## 3. Query Lifecycle (Data Flow)

1.  **Input**: User sends a message via the UI.
2.  **Safety**: `SafetyManager` redacts PII for privacy.
3.  **Preprocessing**: The input is cleaned and converted into an embedding vector using **MiniLM**.
4.  **Retrieval**: The vector is searched against the **FAISS** index to find relevant laws and support messages.
5.  **Generation**: The original query + retrieved laws are sent to **Ollama (Llama 3.2)**.
6.  **Safety Check**: The bot's response is checked for safety/privacy before being sent back.
7.  **Response**: The UI displays the final, empathetic legal advice.

## 4. Preprocessing Layers

### Offline Preprocessing
- **`prepare_data.py`**: Cleans JSON datasets and prepares them for indexing.
- **`build_faiss.py`**: Generates embeddings and builds the FAISS vector database.

### Online Preprocessing
- **PII Scrubbing**: Real-time redaction of sensitive data.
- **Intent Normalization**: Formatting user input to improve detection accuracy.
