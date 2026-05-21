import json
import requests
import sys
import os

def test_informational():
    url = "http://127.0.0.1:5001/chat"
    
    # We need to simulate a session or mock the Flask app
    # Since we can't easily start the server and keep it running here, 
    # we'll use the Flask test client approach if possible, but for simplicity
    # I'll just look at the intent classification first.

    print("🧪 Testing Informational Intent Classification...")
    
    # Import chatbot functions
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from chatbot import detect_intent
    
    test_cases = [
        "what is sexual harassment",
        "define FIR",
        "tell me about domestic violence laws",
        "how to file a complaint",
        "meaning of harassment",
        "what are my rights",
        "cyber harassment",
        "sexual harassment",
        "stalking",
        "what is blackmail",
        "explain revenge porn"
    ]
    
    for text in test_cases:
        intent = detect_intent(text)
        if intent == "informational_query":
            print(f"  ✅ '{text}' -> informational_query")
        else:
            print(f"  ❌ '{text}' -> {intent}")

    print("\n🧪 Testing Emergency Priority over Information...")
    emergency_cases = [
        "what is the meaning of suicide",
        "how to kill myself",
        "emergency help needed now"
    ]
    
    for text in emergency_cases:
        intent = detect_intent(text)
        if intent == "emergency_threat" or intent == "suicidal_risk":
            print(f"  ✅ '{text}' -> {intent} (Emergency prioritized)")
        else:
            print(f"  ❌ '{text}' -> {intent} (Should be emergency)")

if __name__ == "__main__":
    test_informational()
