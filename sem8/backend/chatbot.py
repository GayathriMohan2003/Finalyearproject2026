from flask import Flask, request, jsonify, send_from_directory, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
import os
import json
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from typing import Tuple, List, Dict, Any
import random
import requests
import sqlite3
import re
from utils import scrape_livelaw, get_wiki_definition, search_lawyers_online, search_police_stations_online
from content_safety import SafetyManager
from secure_vault import SecureVault

from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

# ---------------- CONFIG ----------------
# Ollama Configuration (runs locally, no API key needed)
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "llama3.2:1b"  # Faster model

# Test Ollama connection
def test_ollama_connection():
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2)
        if response.status_code == 200:
            models = response.json().get('models', [])
            if models:
                model_names = [m['name'] for m in models]
                print(f"✅ Ollama connected! Available models: {model_names}")
                return True
            else:
                print("⚠️ Ollama is running but no models are installed.")
                print(f"   Run: ollama pull {OLLAMA_MODEL}")
                return False
    except requests.exceptions.RequestException:
        print("⚠️ Ollama is not running. Please start Ollama service.")
        return False

ollama_available = test_ollama_connection()

# ---------------- PATHS ----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "frontend"))
FAISS_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "faiss_db"))
STATIC_DIR = os.path.normpath(os.path.join(FRONTEND_DIR, "static"))
DATASETS_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "datasets"))

# ---------------- APP ----------------
app = Flask(__name__, static_folder=STATIC_DIR, static_url_path='/static')
app.secret_key = 'legal_aid_chatbot_secret_key_2024'
CORS(app, supports_credentials=True)

# ---------------- LOAD MODEL ----------------
print("🧠 Loading embedding model...")
# Force offline mode to prevent network timeouts/lag
os.environ["HF_HUB_OFFLINE"] = "1"

# Path to the specific cached snapshot we found
# Path to the specific cached snapshot (Dynamic Lookup)
HUB_PATH = os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub", "models--sentence-transformers--all-MiniLM-L6-v2", "snapshots")
CACHE_PATH = None

if os.path.exists(HUB_PATH):
    try:
        # Get all subdirectories (snapshots)
        snapshots = [d for d in os.listdir(HUB_PATH) if os.path.isdir(os.path.join(HUB_PATH, d))]
        if snapshots:
            # Sort by modification time to get the latest (or just pick one)
            latest_snapshot = sorted(snapshots, key=lambda x: os.path.getmtime(os.path.join(HUB_PATH, x)), reverse=True)[0]
            CACHE_PATH = os.path.join(HUB_PATH, latest_snapshot)
    except Exception as e:
        print(f"⚠️ Error finding snapshots: {e}")

try:
    if CACHE_PATH and os.path.exists(CACHE_PATH):
        print(f"📂 Loading from detected cache path: {CACHE_PATH}")
        model = SentenceTransformer(CACHE_PATH)
    else:
        print("⚠️ Cache path not found, letting SentenceTransformer resolve it...")
        model = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
    print("✅ Loaded embedding model.")
except Exception as e:
    print(f"❌ Failed to load embedding model: {e}")
    # Fallback to standard load if all else fails (might hang if no net)
    model = SentenceTransformer("all-MiniLM-L6-v2")

# ---------------- LOAD DATASETS ----------------
def load_json(filename):
    filepath = os.path.join(DATASETS_DIR, filename)
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

emotional_support = load_json("emotional_support.json")
intake_data = load_json("intake_questions.json")
intent_data = load_json("intent_classification.json")

# Get intake questions list
INTAKE_QUESTIONS = intake_data.get("fir_required_details", [])

# ---------------- LOAD FAISS INDEX ----------------
def load_faiss(name: str) -> Tuple[Any, List[Dict[str, Any]]]:
    try:
        index_path = os.path.join(FAISS_DIR, f"{name}.index")
        meta_path = os.path.join(FAISS_DIR, f"{name}_meta.json")

        if not os.path.exists(index_path) or not os.path.exists(meta_path):
            print(f"⚠️ FAISS files not found for '{name}'")
            return None, []

        index = faiss.read_index(index_path)
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        print(f"✅ Loaded FAISS index: {name}")
        return index, meta

    except Exception as e:
        print(f"❌ Failed to load FAISS '{name}': {e}")
        return None, []

# Load all indexes
indexes = {
    "lawyers": load_faiss("lawyers"),
    "legal_sections": load_faiss("legal_sections"),
    "ngo_helplines": load_faiss("ngo_helplines"),
    "police_stations": load_faiss("police_stations"),
    "emotional_support": load_faiss("emotional_support"),
    "intent_classification": load_faiss("intent_classification")
}

# ---------------- INITIALIZE SAFETY MANAGER ----------------
print("🛡️ Initializing Content Safety System...")
safety_manager = SafetyManager(enable_logging=True)
print("✅ Safety system ready!")

# ---------------- INITIALIZE SECURE VAULT ----------------
print("🔐 Initializing Secure Evidence Vault...")
secure_vault = SecureVault()
print("✅ Secure Vault ready!")

# ---------------- HELPER FUNCTIONS ----------------
def get_random_support(category="support_general"):
    """Get a random emotional support message"""
    messages = emotional_support.get(category, [])
    return random.choice(messages) if messages else ""

def call_ollama(prompt, temperature=0.7, max_tokens=1024):
    """
    Call Ollama API for text generation
    Returns the generated text or None if failed
    """
    if not ollama_available:
        return None
    
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens
                }
            },
            timeout=120
        )
        
        if response.status_code == 200:
            result = response.json()
            return result.get("response", "").strip()
        else:
            print(f"❌ Ollama API error: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ Ollama call failed: {e}")
        return None

def detect_intent(user_msg):
    """Detect the intent/category of harassment from user message"""
    user_msg_lower = user_msg.lower().strip()
    
    def word_match(pattern, text):
        return bool(re.search(rf"\b(?:{pattern})\b", text, re.IGNORECASE))

    # 1. Greetings
    if word_match("hi|hello|hey|greetings|good morning|good evening", user_msg_lower):
        return "greeting"

    # 2. Informational Queries (Requested by User)
    info_prefixes = r"\b(?:what is|define|how to|tell me about|explain|meaning of|information on|details about|what are|who is|where can i|how can i)\b"
    
    # List of specific legal terms/harassment types
    legal_terms = r"cyber harassment|sexual harassment|domestic violence|stalking|child abuse|dowry harassment|workplace harassment|marital rape|blackmail|revenge porn"
    
    # IF the message contains an info prefix OR is JUST a legal term (very short)
    if re.search(info_prefixes, user_msg_lower) or (len(user_msg_lower.split()) <= 3 and word_match(legal_terms, user_msg_lower)):
        # Exception: If it also looks like an emergency, let emergency take priority
        if not word_match("emergency|kill|suicide|help me now|danger|threat", user_msg_lower):
            return "informational_query"
        
    # 3. Targeted keywords for narrow categories (Story-based)
    if word_match("emergency|kill|suicide|danger", user_msg_lower):
        return "emergency_threat"
    if word_match("child|minor|kid", user_msg_lower):
        return "child_abuse"
    if word_match("dowry|gold", user_msg_lower):
        return "dowry_harassment"
    
    # 4. Broader but still important
    if word_match("cyber|online|whatsapp|instagram", user_msg_lower):
        return "cyber_harassment"
    if word_match("stalk|follow", user_msg_lower):
        return "stalking"
    
    # 5. Fallback keywords for broad categories
    if word_match("husband|in-laws|domestic|wife|partner", user_msg_lower):
        return "domestic_violence"
    if word_match("boss|work|office|colleague|manager|hr", user_msg_lower):
        return "workplace_harassment"

    # 6. FAISS fallback for intent classification
    index, meta = indexes.get("intent_classification", (None, []))
    if index is None or not meta:
        return "general_query"
    
    query_emb = model.encode([user_msg]).astype("float32")
    D, I = index.search(query_emb, 1)
    
    if I[0][0] < len(meta):
        return meta[I[0][0]].get("label", "general_query")
    return "general_query"

def search_faiss(index_name, query, top_k=2):
    """Search a FAISS index and return top matches"""
    index, meta = indexes.get(index_name, (None, []))
    if index is None or not meta:
        return []
    
    query_emb = model.encode([query]).astype("float32")
    D, I = index.search(query_emb, top_k)
    
    results = []
    for idx in I[0]:
        if idx < len(meta):
            results.append(meta[idx])
    return results

KERALA_DISTRICTS = [
    "Alappuzha", "Ernakulam", "Idukki", "Kannur", "Kasaragod", 
    "Kollam", "Kottayam", "Kozhikode", "Malappuram", "Palakkad", 
    "Pathanamthitta", "Thiruvananthapuram", "Thrissur", "Wayanad", "Kochi", "Trivandrum", "Calicut"
]

def extract_district(user_input):
    """Refining logic to find district in user text"""
    if not user_input: return "Alappuzha"
    text = user_input.lower()
    for district in KERALA_DISTRICTS:
        if district.lower() in text:
            # Map common variations
            if district.lower() == "kochi": return "Ernakulam"
            if district.lower() == "trivandrum": return "Thiruvananthapuram"
            if district.lower() == "calicut": return "Kozhikode"
            return district
    return "Alappuzha" # Default fallback

def get_final_resources(user_context):
    """Get legal sections based on the conversation context"""
    # Combine all user responses for semantic search
    full_context = " ".join([v for k,v in user_context.items()])
    
    # Extract location if available
    raw_location = user_context.get("user_district", "")
    location = extract_district(raw_location)
    print(f"📍 Extracted Location: {location} (from '{raw_location}')")
    
    # 1. Search Local Database
    lawyers = search_faiss("lawyers", location, 10) # Get more candidates for filtering
    police = search_faiss("police_stations", location, 10) # Get more candidates
    helplines = search_faiss("ngo_helplines", full_context, 5)
    
    # 2. Filter Lawyers by Location (Robust check)
    filtered_lawyers = []
    if lawyers:
        filtered_lawyers = [l for l in lawyers if location.lower() in l.get("location", "").lower()]
    
    # 3. Fallback: Web Scraper if no local lawyers found
    if not filtered_lawyers:
        print(f"⚠️ No local lawyers found for {location}, searching web...")
        filtered_lawyers = search_lawyers_online(location)
    
    # Filter Police by Location
    filtered_police = []
    if police:
        filtered_police = [p for p in police if location.lower() in p.get("area", "").lower() or location.lower() in p.get("location", "").lower()]
    
    return {
        "legal_sections": search_faiss("legal_sections", full_context, 4),
        "lawyers": filtered_lawyers[:3], # Top 3
        "police_stations": filtered_police[:3],
        "helplines": helplines[:3],
        "dataset_location_used": location
    }

def generate_legal_advice_llm(user_story, legal_data):
    """
    RAG: Uses the LLM to generate a natural explanation based on 
    retrieved legal sections and user story.
    """
    if not ollama_available:
        return None

    # Construct Prompt for RAG
    sections_text = "\n".join([f"- {item['section']}: {item['title']} ({item['description']})" for item in legal_data])
    
    prompt = f"""
    You are a deeply compassionate and supportive Legal Aid Assistant. 
    
    USER SITUATION:
    "{user_story}"

    RELEVANT LEGAL SECTIONS (Retrieved from Database):
    {sections_text}

    INSTRUCTIONS:
    1. Start by validating the user's feelings and expressing sincere empathy.
    2. Explain clearly which laws apply to their situation and WHY.
    3. Use warm, reassuring, and non-judgmental language throughout.
    4. Do not invent new laws; use only the provided sections.
    5. Ending should be empowering.
    
    YOUR RESPONSE:
    """
    
    try:
        response_text = call_ollama(prompt, temperature=0.7, max_tokens=1024)
        if response_text:
            return response_text
        else:
            print(f"⚠️ Ollama returned empty response")
            return None
    except Exception as e:
        print(f"❌ Ollama Legal Advice Error: {e}")
        import traceback
        traceback.print_exc()
        return None

# ---------------- DYNAMIC QUESTIONS API ----------------
def generate_questions_llm(initial_msg, intent):
    """
    Uses Ollama to generate dynamic intake questions based on user's story.
    Replaces the static 'intake_questions.json' dataset.
    """
    
    # Common helper to add district question
    def add_district_question(q_list):
        q_list.append({
            "field": "user_district",
            "question": "Finally, which district or city are you currently in? This will help me find local lawyers and police stations for you. (e.g. Alappuzha, Kochi, Thrissur)"
        })
        return q_list

    # Common helper to add evidence question (Requested by User)
    def add_evidence_question(q_list):
        q_list.append({
            "field": "evidence_check",
            "question": "Do you have any evidence such as photos, videos, screenshots, or documents related to this incident? If yes, you will be able to upload them securely in the next step."
        })
        return q_list

    if not ollama_available:
        # Fallback to static if Ollama not available
        qs = []
        if intent == "workplace_harassment": qs = intake_data.get("questions_workplace", INTAKE_QUESTIONS)
        elif intent == "domestic_violence": qs = intake_data.get("questions_domestic", INTAKE_QUESTIONS)
        elif intent == "cyber_harassment": qs = intake_data.get("questions_cyber", INTAKE_QUESTIONS)
        elif intent == "stalking": qs = intake_data.get("questions_stalking", INTAKE_QUESTIONS)
        elif intent == "child_abuse": qs = intake_data.get("questions_child", INTAKE_QUESTIONS)
        else: qs = INTAKE_QUESTIONS
        
        # Create a copy and add evidence then district
        qs_copy = qs.copy()
        qs_copy = add_evidence_question(qs_copy)
        return add_district_question(qs_copy)

    prompt = f"""
    You are a deeply empathetic AI legal assistant helping a victim of harassment.
    
    USER STORY: "{initial_msg}"
    DETECTED CATEGORY: "{intent}"
    
    TASK: Generate 3 specific, sensitive follow-up questions to understand their situation better.
    
    CRITICAL RULES:
    1. READ the user's story carefully. Do NOT ask questions they have already answered.
    2. If they mentioned the perpetrator (e.g. "husband", "boss"), refer to them directly. DO NOT ask "Who is doing this?".
    3. Be warm, supportive, and human. Avoid robotic language.
    4. VARY your questions. Do not ask the same standard questions every time.
    5. Return ONLY a JSON list of strings. Do not add any conversational text.
    
    Good Example:
    ["I am so sorry. Are you and your children safe right now?", "Has he physically hurt you before?", "Do you have a place to go if you need to leave?"]
    
    Bad Example:
    ["Who is the accused?", "When did it happen?", "Describe the incident."]
    """
    
    try:
        # High temperature for variety
        response_text = call_ollama(prompt, temperature=0.9, max_tokens=500)
        
        # LOGGING FOR DEBUGGING
        try:
             with open("llm_debug.log", "a", encoding="utf-8") as f:
                 f.write(f"\n\n--- NEW REQUEST ---\nInput: {initial_msg}\nResponse: {response_text}\n")
        except: pass

        if not response_text:
            print(f"⚠️ Ollama returned empty response for questions")
            qs_fallback = INTAKE_QUESTIONS.copy()
            qs_fallback = add_evidence_question(qs_fallback)
            return add_district_question(qs_fallback)
            
        text = response_text.strip()
        
        # Clean Markdown
        import re
        text = re.sub(r'```json\s*', '', text)
        text = re.sub(r'```\s*', '', text)
        
        # Try to find list brackets
        start = text.find('[')
        end = text.rfind(']')
        
        questions_list = None
        
        if start != -1 and end != -1:
            json_str = text[start:end+1]
            try:
                questions_list = json.loads(json_str)
            except json.JSONDecodeError:
                # Fallback: Try ast.literal_eval for single quotes
                try:
                    import ast
                    questions_list = ast.literal_eval(json_str)
                except:
                     print(f"❌ JSON/AST Parse Failed: {json_str[:50]}...")
            
            # Convert simple strings to the object format required by frontend
            if isinstance(questions_list, list) and len(questions_list) > 0:
                formatted_questions = []
                for i, q in enumerate(questions_list):
                    if isinstance(q, str):
                        # Cleanup: specific fix for double-encoded JSON or dicts as strings
                        q_clean = q.strip()
                        if q_clean.startswith('{') and q_clean.endswith('}'):
                            try:
                                q_parsed = json.loads(q_clean)
                                if isinstance(q_parsed, dict):
                                    # Extract values if it's a dict like {"question": "..."}
                                    q = next(iter(q_parsed.values()))
                            except: pass
                        
                        formatted_questions.append({"field": f"dynamic_q_{i}", "question": q})
                    
                    elif isinstance(q, dict):
                         # Extract value if key is 'question' or just take the first value
                         q_text = q.get("question")
                         if not q_text and q:
                             q_text = next(iter(q.values()))
                         
                         if q_text:
                             formatted_questions.append({"field": f"dynamic_q_{i}", "question": q_text})
                
                if formatted_questions:
                    print(f"✅ Generated {len(formatted_questions)} dynamic questions")
                    formatted_questions = add_evidence_question(formatted_questions)
                    return add_district_question(formatted_questions)

        print(f"⚠️ Could not parse JSON from AI response: {text[:100]}...")
        # Error parsing JSON -> Fallback
        qs_fallback = INTAKE_QUESTIONS.copy()
        qs_fallback = add_evidence_question(qs_fallback)
        return add_district_question(qs_fallback)
        
    except Exception as e:
        print(f"❌ Ollama Question Generation Error: {e}")
        import traceback
        traceback.print_exc()
        # Exception -> Fallback
        qs_fallback = INTAKE_QUESTIONS.copy()
        qs_fallback = add_evidence_question(qs_fallback)
        return add_district_question(qs_fallback)

# ---------------- CONVERSATION STATE ----------------
conversations = {}

def get_conversation(session_id):
    # Validate session_id
    if not session_id or not isinstance(session_id, str):
        session_id = "default"
    
    if session_id not in conversations:
        conversations[session_id] = {
            "state": "initial",
            "question_index": 0,
            "responses": {},
            "intent": None,
            "questions": []
        }
    return conversations[session_id]

# ---------------- FRONTEND ROUTE ----------------
@app.route("/")
def home():
    if 'user' not in session:
        return redirect(url_for('login'))
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/logout")
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

# ---------------- UPLOAD EVIDENCE ----------------
@app.route("/upload_evidence", methods=["POST"])
def upload_evidence():
    try:
        if 'file' not in request.files:
            return jsonify({"success": False, "error": "No file part"}), 400
        
        file = request.files['file']
        session_id = request.form.get('session_id', 'default')
        description = request.form.get('description', '')
        
        if file.filename == '':
            return jsonify({"success": False, "error": "No selected file"}), 400
            
        if file:
            # Read file data
            file_data = file.read()
            
            # Store in secure vault
            result = secure_vault.store_evidence(
                session_id=session_id,
                file_data=file_data,
                original_filename=file.filename,
                description=description
            )
            
            if result['success']:
                return jsonify({
                    "success": True,
                    "message": "File uploaded and secured successfully.",
                    "file_id": result['file_id'],
                    "category": result['category']
                })
            else:
                return jsonify({"success": False, "error": result.get('error')}), 400
                
    except Exception as e:
        print(f"❌ Upload error: {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500

# ---------------- RESET CONVERSATION ----------------
@app.route("/reset", methods=["POST"])
def reset_conversation():
    session_id = request.get_json().get('session_id', 'default')
    if session_id in conversations:
        del conversations[session_id]
    return jsonify({"status": "reset", "message": "Conversation reset successfully."})

# ---------------- CHAT API ----------------
@app.route("/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json()
        if not data:
            return jsonify({
                "message": "Invalid request format.",
                "state": "error",
                "show_resources": False
            }), 400
        
        user_msg = data.get("message", "").strip()
        session_id = data.get("session_id", "default")
        
        # Check if user is logged in
        if 'user' not in session:
            return jsonify({
                "message": "Please log in to use the chatbot.",
                "state": "error",
                "show_resources": False,
                "needs_login": True
            }), 401
        
        # Validate session_id
        if not session_id:
            session_id = "default"
        
        # Get or create conversation state
        conv = get_conversation(session_id)
        
        if not user_msg:
            return jsonify({
                "message": get_random_support("support_general"),
                "question": "Please tell me what happened. I'm here to help you.",
                "state": "waiting",
                "show_resources": False
            })
        
        # ============ CONTENT SAFETY CHECK ============
        # Process user message through safety system
        safety_result = safety_manager.process_user_message(session_id, user_msg)
        
        # Use the safe (PII-redacted) message for processing
        safe_user_msg = safety_result['safe_message']
        safety_report = safety_result['safety_report']
        crisis_response = safety_result['crisis_response']
        
        # If crisis intervention is needed, provide immediate help
        if crisis_response:
            print(f"🚨 CRISIS DETECTED for session {session_id[:8]}...")
            
            # Format crisis resources for frontend
            crisis_resources = []
            for resource in crisis_response['resources']:
                crisis_resources.append({
                    "name": resource['name'],
                    "phone": resource['phone'],
                    "available": resource['available']
                })
            
            return jsonify({
                "message": crisis_response['message'],
                "state": "crisis",
                "show_resources": True,
                "crisis_resources": crisis_resources,
                "recommendation": crisis_response['recommendation'],
                "is_crisis": True
            })
        
        # Prepare safety notice if PII detected
        safety_notice = ""
        if safety_report.get('pii_detected'):
            types = [t.replace('_', ' ').title() for t in safety_report['pii_detected'].keys()]
            safety_notice = f"<br><br>🔒 <em>[System] I have detected and redacted your personal details ({', '.join(types)}) from my internal records for your privacy.</em>"

        # Log safety metrics (for monitoring)
        if safety_report['pii_detected']:
            print(f"🔒 PII detected and redacted: {list(safety_report['pii_detected'].keys())}")
        if safety_report['risk_score'] > 5:
            print(f"⚠️ High risk content detected (score: {safety_report['risk_score']}/10)")
        

        # STATE MACHINE
        if conv["state"] == "initial":
            # First message - detect intent and start intake (use safe message)
            conv["intent"] = detect_intent(safe_user_msg)
            
            # Handle greetings specifically
            if conv["intent"] == "greeting":
                return jsonify({
                    "message": "Hello! I am your AI Legal Assistant. I'm here to support you." + safety_notice,
                    "question": "Please describe your situation in a few sentences so I can help you better.",
                    "state": "initial",  # Stay in initial state
                    "show_resources": False
                })

            # Handle informational queries immediately (Requested by User)
            if conv["intent"] == "informational_query":
                print(f"ℹ️ Informational query detected: {safe_user_msg}")
                
                # 1. Get Wiki definition
                # Clean prompt to get better term for Wiki
                info_patterns = r"\b(?:what is|define|how to|tell me about|explain|meaning of|information on|details about|what are|who is|where can i|how can i)\b"
                search_term = re.sub(info_patterns, "", safe_user_msg, flags=re.IGNORECASE).strip().strip('?')
                legal_wiki = get_wiki_definition(search_term)
                
                # 2. Get Legal Resources
                resources = get_final_resources({"initial_message": safe_user_msg})
                legal_sections = resources.get("legal_sections", [])
                
                # 3. Generate LLM Advice/Explanation
                llm_advice = generate_legal_advice_llm(safe_user_msg, legal_sections)
                
                conv["state"] = "complete" # Move to complete state after answering
                
                return jsonify({
                    "message": f"I can certainly help you understand that." + safety_notice,
                    "state": "complete",
                    "show_resources": True,
                    "llm_advice": llm_advice,
                    "legal_wiki": legal_wiki,
                    "legal_sections": legal_sections,
                    "lawyers": resources.get("lawyers", []),
                    "police_stations": resources.get("police_stations", [])[:3],
                    "helplines": resources.get("helplines", []),
                    "informational": True
                })

            conv["responses"]["initial_message"] = safe_user_msg  # Store PII-redacted version
            conv["state"] = "intake"
            conv["question_index"] = 0
            
            # Replace static questions with API-generated ones (use safe message)
            conv["questions"] = generate_questions_llm(safe_user_msg, conv["intent"])
            
            questions = conv["questions"]

            # Check for emergency
            if conv["intent"] == "emergency_threat":
                emergency_support = get_random_support("emergency_support")
                resources = get_final_resources(conv["responses"])
                conv["state"] = "complete"
                
                return jsonify({
                    "message": f"⚠️ {emergency_support}" + safety_notice,
                    "state": "emergency",
                    "show_resources": True,
                    **resources,
                    "emergency": True
                })
            
            # Start with empathy and first question
            support_msg = get_random_support("support_after_disclosure")
            first_question = questions[0]["question"] if questions else "Can you tell me more?"
            
            return jsonify({
                "message": support_msg + safety_notice,
                "question": first_question,
                "state": "intake",
                "show_resources": False
            })
        
        elif conv["state"] == "intake":
            # Get current questions list from session (default to global if missing)
            questions = conv.get("questions", INTAKE_QUESTIONS)
            
            # Save the response to current question (use safe message to protect PII)
            if conv["question_index"] < len(questions):
                current_q = questions[conv["question_index"]]
                conv["responses"][current_q["field"]] = safe_user_msg
            
            # Move to next question
            conv["question_index"] += 1
            
            # Check if we have more questions
            if conv["question_index"] < len(questions):
                next_question = questions[conv["question_index"]]
                support_msg = get_random_support("support_during_details")
                
                return jsonify({
                    "message": support_msg + safety_notice,
                    "question": next_question["question"],
                    "state": "intake",
                    "show_resources": False
                })
            else:
                # All questions answered - provide final resources with RAG+LLM
                conv["state"] = "complete"
                
                # 1. RETRIEVE (Recall)
                resources = get_final_resources(conv["responses"])
                legal_sections = resources.get("legal_sections", [])
                
                # 2. PARALLEL EXECUTION (Speed Boost 🚀)
                import concurrent.futures
                
                full_story = " ".join([v for k,v in conv["responses"].items()])
                intent_term = conv["intent"].replace('_', ' ')
                location = resources.get("dataset_location_used", "Kerala")

                with concurrent.futures.ThreadPoolExecutor() as executor:
                    # Submit all tasks at once
                    future_llm = executor.submit(generate_legal_advice_llm, full_story, legal_sections)
                    future_news = executor.submit(scrape_livelaw)
                    future_wiki = executor.submit(get_wiki_definition, intent_term)
                    future_police = executor.submit(search_police_stations_online, location)
                    
                    # Wait for results
                    llm_advice = future_llm.result()
                    latest_news = future_news.result()
                    legal_wiki = future_wiki.result()
                    web_police = future_police.result()

                # Combine local and web police results
                final_police = resources.get("police_stations", []) + web_police
                # Deduplicate based on name
                seen_names = set()
                unique_police = []
                for p in final_police:
                    if p["name"] not in seen_names:
                        unique_police.append(p)
                        seen_names.add(p["name"])

                closure_msg = get_random_support("closure_support")
                empowerment = get_random_support("empowerment_messages")
                
                # Safety check: Ensure LLM advice doesn't contain PII
                if llm_advice:
                    llm_safety = safety_manager.process_bot_response(session_id, llm_advice)
                    llm_advice = llm_safety['safe_response']
                    if llm_safety['pii_leaked']:
                        print(f"⚠️ PII found in LLM response and redacted!")
                
                return jsonify({
                    "message": f"💙 {closure_msg}" + safety_notice,
                    "empowerment": empowerment,
                    "state": "complete",
                    "show_resources": True,
                    "llm_advice": llm_advice,
                    "legal_sections": legal_sections,
                    "lawyers": resources.get("lawyers", []),
                    "police_stations": unique_police[:5], # Show top 5
                    "helplines": resources.get("helplines", []),
                    "latest_news": latest_news,
                    "legal_wiki": legal_wiki,
                    "fir_guidance": intake_data.get("fir_steps_general", []),
                    "evidence_tips": intake_data.get("fir_evidence_guidance", []),
                    "allow_upload": True  # Enable secure file upload in frontend
                })
        
        elif conv["state"] == "complete":
            # Conversation is complete, user can ask follow-up
            support_msg = get_random_support("support_general")
            
            # Search based on new query (use safe message)
            resources = get_final_resources({"initial_message": safe_user_msg})
            legal_sections = resources.get("legal_sections", [])
            
            # Generate new advice (use safe message)
            llm_advice = generate_legal_advice_llm(safe_user_msg, legal_sections)
            
            return jsonify({
                "message": support_msg + safety_notice,
                "state": "followup",
                "show_resources": True,
                "llm_advice": llm_advice,
                "legal_sections": legal_sections
            })
        
        # Default fallback
        return jsonify({
            "message": get_random_support("support_general") + safety_notice,
            "question": "I'm here to help. Please tell me what happened.",
            "state": "waiting",
            "show_resources": False
        })

    except Exception as e:
        print("🔥 Chat error:", e)
        import traceback
        error_info = traceback.format_exc()
        traceback.print_exc()
        
        # Write error to file so we can debug
        with open("error_log.txt", "w") as f:
            f.write(f"Error: {str(e)}\n\nTraceback:\n{error_info}")
            
# ---------------- SOS EMERGENCY API ----------------
@app.route("/sos", methods=["POST"])
def sos_emergency():
    try:
        session_id = request.json.get('session_id', 'default')
        conv = get_conversation(session_id)
        
        # 1. Fetch Emergency Helplines from FAISS
        # We search with "emergency" keyword to get the most relevant ones
        helplines = search_faiss("ngo_helplines", "emergency police help", 10)
        
        # 2. Fetch Police Stations based on last known location or general
        location = conv["responses"].get("user_district", "Kerala")
        police = search_faiss("police_stations", location, 5)
        
        return jsonify({
            "success": True,
            "message": "🆘 EMERGENCY SOS ACTIVATED. Please find a safe location and call the authorities immediately.",
            "emergency_instructions": [
                "1. If you are in immediate danger, call 112 or 100 right now.",
                "2. Find a well-lit public space or reach out to someone you trust.",
                "3. Keep your phone charged and stay on the line with help if possible."
            ],
            "helplines": helplines,
            "police_stations": police,
            "show_resources": True,
            "is_emergency": True
        })
    except Exception as e:
        print(f"🔥 SOS Error: {e}")
        return jsonify({"success": False, "message": "Failed to activate SOS system. Please call 112 directly."}), 500
# ---------------- SIGNUP API ----------------
@app.route('/signup', methods=['POST'])
def signup():

    data = request.json
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT
    )
    """)

    hashed_password = generate_password_hash(password)

    try:
        cursor.execute(
            "INSERT INTO users (name,email,password) VALUES (?,?,?)",
            (name,email,hashed_password)
        )
        conn.commit()
        conn.close()

        return jsonify({"message":"Signup successful"})

    except Exception as e:
        print(f"Signup error: {e}")
        conn.close()
        return jsonify({"message":"User already exists or signup failed"})
# ---------------- LOGIN API ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return send_from_directory(FRONTEND_DIR, "login.html")

    data = request.json
    email = data.get("email")
    password = data.get("password")

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM users WHERE email=?",
        (email,)
    )

    user = cursor.fetchone()
    conn.close()

    if user:
        # Check hashed password
        stored_password = user[3] # Index 3 is password
        if check_password_hash(stored_password, password):
            session['user'] = email
            return jsonify({"success": True, "message":"Login successful"})
        else:
            return jsonify({"success": False, "message":"Invalid credentials"})
    else:
        return jsonify({"success": False, "message":"Invalid credentials"})
# ---------------- RUN ----------------
if __name__ == "__main__":
    print("🚀 Starting Legal Aid Chatbot API...")
    print(f"📁 Frontend: {FRONTEND_DIR}")
    print(f"📁 Datasets: {DATASETS_DIR}")
    print(f"📊 Intake questions loaded: {len(INTAKE_QUESTIONS)}")
    app.run(debug=True, port=5001)
