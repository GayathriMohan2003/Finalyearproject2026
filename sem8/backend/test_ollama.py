"""
Test script for Ollama integration
Run this after installing Ollama to verify everything works
"""

import requests
import json

OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "llama3.2:1b"


def test_ollama_connection():
    """Test if Ollama is running"""
    print("🔍 Testing Ollama connection...")
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2)
        if response.status_code == 200:
            models = response.json().get('models', [])
            if models:
                print(f"✅ Ollama connected! Available models:")
                for model in models:
                    print(f"   - {model['name']}")
                return True
            else:
                print("⚠️ Ollama is running but no models are installed.")
                print(f"   Run: ollama pull {OLLAMA_MODEL}")
                return False
    except requests.exceptions.RequestException as e:
        print(f"❌ Ollama is not running: {e}")
        print("   Please start Ollama service")
        return False

def test_ollama_generate():
    """Test text generation with Ollama"""
    print("\n🧪 Testing text generation...")
    
    prompt = "You are a legal assistant. Explain in one sentence what workplace harassment means."
    
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "num_predict": 100
                }
            },
            timeout=120
        )
        
        if response.status_code == 200:
            result = response.json()
            generated_text = result.get("response", "").strip()
            print(f"✅ Generation successful!")
            print(f"   Prompt: {prompt}")
            print(f"   Response: {generated_text}")
            return True
        else:
            print(f"❌ Generation failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Generation error: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("OLLAMA INTEGRATION TEST")
    print("=" * 60)
    
    # Test 1: Connection
    connection_ok = test_ollama_connection()
    
    if connection_ok:
        # Test 2: Generation
        generation_ok = test_ollama_generate()
        
        if generation_ok:
            print("\n" + "=" * 60)
            print("✅ ALL TESTS PASSED! Ollama is ready to use.")
            print("=" * 60)
        else:
            print("\n⚠️ Connection OK but generation failed.")
    else:
        print("\n❌ Please install and start Ollama first.")
        print("\nSteps:")
        print("1. Download from: https://ollama.com/download/windows")
        print("2. Install and run Ollama")
        print(f"3. Run: ollama pull {OLLAMA_MODEL}")
        print("4. Run this test again")
