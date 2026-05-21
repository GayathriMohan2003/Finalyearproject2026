import requests
import sqlite3
import os

BASE_URL = "http://127.0.0.1:5001"

def test_auth():
    print("🔍 Testing Authentication Flow...")
    
    # 1. Test Signup
    signup_data = {
        "name": "Test User",
        "email": "test@example.com",
        "password": "password123"
    }
    
    # Try signup
    try:
        response = requests.post(f"{BASE_URL}/signup", json=signup_data)
        print(f"Signup Response: {response.json()}")
    except Exception as e:
        print(f"Signup Connection Error: {e}")

    # 2. Verify Database Content (Hashed Password)
    db_path = os.path.join(os.path.dirname(__file__), "users.db")
    if os.path.exists(db_path):
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM users WHERE email='test@example.com'")
        row = cursor.fetchone()
        if row:
            stored_pwd = row[0]
            print(f"Stored Password in DB: {stored_pwd[:20]}... (Length: {len(stored_pwd)})")
            if "pbkdf2:sha256" in stored_pwd or "scrypt" in stored_pwd:
                print("✅ Password is successfully hashed!")
            else:
                print("❌ Password is NOT hashed!")
        conn.close()

    # 3. Test Login
    login_data = {
        "email": "test@example.com",
        "password": "password123"
    }
    
    try:
        session = requests.Session()
        response = session.post(f"{BASE_URL}/login", json=login_data)
        print(f"Login Response: {response.json()}")
        
        if response.json().get("success"):
            print("✅ Login successful with correct credentials!")
            
            # Test protected route
            protected_res = session.get(f"{BASE_URL}/")
            if protected_res.status_code == 200 and "Legal Aid Chatbot" in protected_res.text:
                print("✅ Protected route accessible after login!")
            else:
                print(f"❌ Protected route access failed: {protected_res.status_code}")
        else:
            print("❌ Login failed with correct credentials!")

    except Exception as e:
        print(f"Login Connection Error: {e}")

if __name__ == "__main__":
    test_auth()
