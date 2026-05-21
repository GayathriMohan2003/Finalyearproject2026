"""
Test script to verify all chatbot components are working correctly
"""
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 60)
print("🧪 CHATBOT COMPONENT TEST")
print("=" * 60)

# Test 1: Environment Variables
print("\n1️⃣ Testing Environment Variables...")
from dotenv import load_dotenv
load_dotenv()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
if GEMINI_API_KEY and GEMINI_API_KEY != "YOUR_GEMINI_API_KEY_HERE":
    print(f"   ✅ Gemini API Key: {GEMINI_API_KEY[:10]}...{GEMINI_API_KEY[-4:]}")
else:
    print("   ❌ Gemini API Key not set!")

# Test 2: Gemini API Connection
print("\n2️⃣ Testing Gemini API Connection...")
try:
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-1.5-flash")
    
    response = model.generate_content("Say 'Hello, I am working!' in one sentence.")
    if response and hasattr(response, 'text'):
        print(f"   ✅ Gemini Response: {response.text[:50]}...")
    else:
        print("   ⚠️ Gemini returned empty response")
except Exception as e:
    print(f"   ❌ Gemini Error: {e}")

# Test 3: FAISS Indexes
print("\n3️⃣ Testing FAISS Indexes...")
FAISS_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "faiss_db"))
required_indexes = ["lawyers", "legal_sections", "ngo_helplines", "police_stations", "emotional_support", "intent_classification"]

for idx_name in required_indexes:
    index_path = os.path.join(FAISS_DIR, f"{idx_name}.index")
    meta_path = os.path.join(FAISS_DIR, f"{idx_name}_meta.json")
    
    if os.path.exists(index_path) and os.path.exists(meta_path):
        print(f"   ✅ {idx_name}")
    else:
        print(f"   ❌ {idx_name} - Files missing!")

# Test 4: Datasets
print("\n4️⃣ Testing Datasets...")
DATASETS_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "datasets"))
required_datasets = ["emotional_support.json", "intake_questions.json", "intent_classification.json"]

for dataset in required_datasets:
    dataset_path = os.path.join(DATASETS_DIR, dataset)
    if os.path.exists(dataset_path):
        print(f"   ✅ {dataset}")
    else:
        print(f"   ❌ {dataset} - File missing!")

# Test 5: External APIs
print("\n5️⃣ Testing External APIs...")

# Wikipedia
try:
    from utils import get_wiki_definition
    wiki_result = get_wiki_definition("Indian Penal Code")
    if wiki_result:
        print(f"   ✅ Wikipedia API: {wiki_result['title']}")
    else:
        print("   ⚠️ Wikipedia API: No result (might be network issue)")
except Exception as e:
    print(f"   ❌ Wikipedia Error: {e}")

# LiveLaw Scraper
try:
    from utils import scrape_livelaw
    news = scrape_livelaw()
    if news:
        print(f"   ✅ LiveLaw Scraper: Found {len(news)} articles")
    else:
        print("   ⚠️ LiveLaw Scraper: No articles (might be network issue)")
except Exception as e:
    print(f"   ❌ LiveLaw Error: {e}")

# Test 6: Embedding Model
print("\n6️⃣ Testing Embedding Model...")
try:
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("all-MiniLM-L6-v2")
    embedding = model.encode(["test sentence"])
    print(f"   ✅ Embedding Model: Generated {len(embedding[0])}-dim vector")
except Exception as e:
    print(f"   ❌ Embedding Error: {e}")

print("\n" + "=" * 60)
print("✅ TEST COMPLETE")
print("=" * 60)
