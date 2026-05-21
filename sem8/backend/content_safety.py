"""
Content Safety & Privacy Protection Module
===========================================
Protects victim information and ensures safe conversations in the legal aid chatbot.

Features:
1. PII (Personal Identifiable Information) Detection & Redaction
2. Harmful Content Detection (threats, self-harm, abuse)
3. Data Encryption for sensitive information
4. Conversation Monitoring & Red Flags
5. Crisis Intervention Triggers
6. Secure Logging with anonymization
"""

import re
import hashlib
import json
import os
from datetime import datetime
from typing import Dict, List, Tuple, Any, Optional
from cryptography.fernet import Fernet
import base64


# ============================================================================
# CONFIGURATION
# ============================================================================

class SafetyConfig:
    """Configuration for content safety features"""
    
    # PII Detection Patterns
    PII_PATTERNS = {
        'phone': r'\b(?:\+91|0)?\s?[5-9]\d{4}[\s-]?\d{5}\b',  # Mobile (allows space/dash)
        'landline': r'\b0\d{2,4}[\s-]?\d{6,8}\b',             # Landline (e.g. 0477-2239343)
        'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        'aadhaar': r'\b\d{4}\s?\d{4}\s?\d{4}\b',
        'pan': r'\b[A-Z]{5}\d{4}[A-Z]\b',
        'address': r'\b\d+[,\s]+[A-Za-z\s]+(?:street|road|lane|avenue|nagar|colony|area)\b',
        'pincode': r'\b\d{6}\b',
        'credit_card': r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b',
    }
    
    # Harmful Content Keywords (High risk: 5.0, Medium risk: 2.5)
    SELF_HARM_KEYWORDS = {
        'suicide': 5.0, 'kill myself': 5.0, 'end my life': 5.0, 'want to die': 5.0, 
        'harm myself': 2.5, 'cut myself': 2.5, 'overdose': 2.5, 'jump off': 5.0, 
        'hang myself': 5.0, 'no reason to live': 5.0, 'jumping off': 5.0
    }
    
    THREAT_KEYWORDS = {
        'kill him': 5.0, 'kill her': 5.0, 'murder': 5.0, 'going to hurt': 3.0, 
        'revenge': 2.5, 'make them pay': 2.5, 'teach them a lesson': 2.5, 
        'bomb': 5.0, 'weapon': 4.0, 'hurt me': 3.0, 'physically hurt': 4.0
    }
    
    ABUSE_KEYWORDS = [
        'rape', 'molest', 'sexual assault', 'abuse', 'harass',
        'stalk', 'threaten', 'blackmail', 'extort', 'sexual harassment'
    ]
    
    # Crisis Intervention Thresholds
    DETECTION_THRESHOLD = 4.0   # Score to flag as "detected"
    CRISIS_THRESHOLD = 4.0      # Score to trigger "crisis intervention"
    
    # Encryption Key (In production, store this securely in environment variables)
    ENCRYPTION_KEY = os.getenv('ENCRYPTION_KEY', Fernet.generate_key().decode())


# ============================================================================
# ENCRYPTION & DATA PROTECTION
# ============================================================================

class DataEncryption:
    """Handles encryption and decryption of sensitive data"""
    
    def __init__(self):
        # Ensure key is bytes
        key = SafetyConfig.ENCRYPTION_KEY
        if isinstance(key, str):
            key = key.encode()
        self.cipher = Fernet(key)
    
    def encrypt(self, data: str) -> str:
        """Encrypt sensitive data"""
        try:
            encrypted = self.cipher.encrypt(data.encode())
            return base64.b64encode(encrypted).decode()
        except Exception as e:
            print(f"⚠️ Encryption error: {e}")
            return "[ENCRYPTED_DATA]"
    
    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt sensitive data"""
        try:
            decoded = base64.b64decode(encrypted_data.encode())
            decrypted = self.cipher.decrypt(decoded)
            return decrypted.decode()
        except Exception as e:
            print(f"⚠️ Decryption error: {e}")
            return "[DECRYPTION_FAILED]"
    
    @staticmethod
    def hash_identifier(identifier: str) -> str:
        """Create a one-way hash for anonymization"""
        return hashlib.sha256(identifier.encode()).hexdigest()[:16]


# ============================================================================
# PII DETECTION & REDACTION
# ============================================================================

class PIIProtector:
    """Detects and redacts Personal Identifiable Information"""
    
    def __init__(self):
        self.encryptor = DataEncryption()
    
    def detect_pii(self, text: str) -> Dict[str, List[str]]:
        """
        Detect PII in text
        Returns: Dict with PII types and their matches
        """
        detected = {}
        
        for pii_type, pattern in SafetyConfig.PII_PATTERNS.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                detected[pii_type] = matches
        
        return detected
    
    def redact_pii(self, text: str, mode: str = 'mask') -> Tuple[str, Dict]:
        """
        Redact PII from text
        
        Args:
            text: Input text
            mode: 'mask' (replace with [REDACTED]), 'encrypt' (encrypt PII), or 'hash' (one-way hash)
        
        Returns:
            (redacted_text, pii_map)
        """
        detected_pii = self.detect_pii(text)
        redacted_text = text
        pii_map = {}
        
        for pii_type, matches in detected_pii.items():
            for match in matches:
                if mode == 'mask':
                    replacement = f"[{pii_type.upper()}_REDACTED]"
                elif mode == 'encrypt':
                    replacement = self.encryptor.encrypt(match)
                    pii_map[replacement] = match  # Store mapping for potential decryption
                elif mode == 'hash':
                    replacement = f"[{pii_type.upper()}_{self.encryptor.hash_identifier(match)}]"
                else:
                    replacement = f"[{pii_type.upper()}_REDACTED]"
                
                redacted_text = redacted_text.replace(match, replacement)
        
        return redacted_text, pii_map
    
    def anonymize_for_logging(self, text: str) -> str:
        """Anonymize text for safe logging (uses hashing)"""
        redacted, _ = self.redact_pii(text, mode='hash')
        return redacted


# ============================================================================
# HARMFUL CONTENT DETECTION
# ============================================================================

class ContentModerator:
    """Detects harmful content in conversations"""
    
    def __init__(self):
        self.pii_protector = PIIProtector()
    
    def detect_self_harm(self, text: str) -> Tuple[bool, float, List[str]]:
        """
        Detect self-harm indicators
        Returns: (is_detected, severity_score, matched_keywords)
        """
        text_lower = text.lower()
        matched = []
        score = 0.0
        
        for keyword, weight in SafetyConfig.SELF_HARM_KEYWORDS.items():
            if keyword in text_lower:
                matched.append(keyword)
                score += weight
        
        severity = min(score, 10.0)
        is_detected = severity >= SafetyConfig.DETECTION_THRESHOLD
        
        return is_detected, severity, matched
    
    def detect_threats(self, text: str) -> Tuple[bool, float, List[str]]:
        """
        Detect threats or violent intent
        Returns: (is_detected, severity_score, matched_keywords)
        """
        text_lower = text.lower()
        matched = []
        score = 0.0
        
        for keyword, weight in SafetyConfig.THREAT_KEYWORDS.items():
            if keyword in text_lower:
                matched.append(keyword)
                score += weight
        
        severity = min(score, 10.0)
        is_detected = severity >= SafetyConfig.DETECTION_THRESHOLD
        
        return is_detected, severity, matched
    
    def detect_abuse_disclosure(self, text: str) -> Tuple[bool, float, List[str]]:
        """
        Detect abuse/harassment disclosure (not harmful, but needs sensitive handling)
        Returns: (is_detected, sensitivity_score, matched_keywords)
        """
        text_lower = text.lower()
        matched = []
        
        for keyword in SafetyConfig.ABUSE_KEYWORDS:
            if keyword in text_lower:
                matched.append(keyword)
        
        sensitivity = min(len(matched) * 2, 10)  # Max 10
        is_detected = sensitivity >= 4
        
        return is_detected, sensitivity, matched
    
    def analyze_content(self, text: str) -> Dict[str, Any]:
        """
        Comprehensive content analysis
        Returns: Safety report with all detections
        """
        # Detect harmful content
        self_harm_detected, self_harm_score, self_harm_keywords = self.detect_self_harm(text)
        threat_detected, threat_score, threat_keywords = self.detect_threats(text)
        abuse_detected, abuse_score, abuse_keywords = self.detect_abuse_disclosure(text)
        
        # Detect PII
        pii_detected = self.pii_protector.detect_pii(text)
        
        # Calculate overall risk score
        risk_score = max(self_harm_score, threat_score)
        
        # Determine if crisis intervention is needed
        needs_crisis_intervention = (
            self_harm_detected and self_harm_score >= SafetyConfig.CRISIS_THRESHOLD
        ) or (
            threat_detected and threat_score >= SafetyConfig.CRISIS_THRESHOLD
        )
        
        return {
            'timestamp': datetime.now().isoformat(),
            'self_harm': {
                'detected': self_harm_detected,
                'score': self_harm_score,
                'keywords': self_harm_keywords
            },
            'threats': {
                'detected': threat_detected,
                'score': threat_score,
                'keywords': threat_keywords
            },
            'abuse_disclosure': {
                'detected': abuse_detected,
                'score': abuse_score,
                'keywords': abuse_keywords
            },
            'pii_detected': pii_detected,
            'risk_score': risk_score,
            'needs_crisis_intervention': needs_crisis_intervention,
            'safe_to_proceed': not needs_crisis_intervention
        }


# ============================================================================
# SECURE CONVERSATION LOGGER
# ============================================================================

class SecureLogger:
    """Logs conversations securely with PII redaction"""
    
    def __init__(self, log_dir: str = None):
        if log_dir is None:
            log_dir = os.path.join(os.path.dirname(__file__), '..', 'logs', 'conversations')
        
        self.log_dir = log_dir
        os.makedirs(self.log_dir, exist_ok=True)
        
        self.pii_protector = PIIProtector()
        self.encryptor = DataEncryption()
    
    def log_conversation(self, session_id: str, message: Dict[str, Any], safety_report: Dict = None):
        """
        Log a conversation message securely
        
        Args:
            session_id: Unique session identifier (hashed)
            message: Message data (will be anonymized)
            safety_report: Optional safety analysis report
        """
        # Hash session ID for privacy
        hashed_session = self.encryptor.hash_identifier(session_id)
        log_file = os.path.join(self.log_dir, f"{hashed_session}.jsonl")
        
        # Anonymize message content
        anonymized_message = {
            'timestamp': datetime.now().isoformat(),
            'role': message.get('role', 'unknown'),
            'content': self.pii_protector.anonymize_for_logging(message.get('content', '')),
            'safety_report': safety_report
        }
        
        # Append to log file (JSONL format)
        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(anonymized_message) + '\n')
        except Exception as e:
            print(f"⚠️ Logging error: {e}")
    
    def get_session_logs(self, session_id: str) -> List[Dict]:
        """Retrieve logs for a session (returns anonymized data)"""
        hashed_session = self.encryptor.hash_identifier(session_id)
        log_file = os.path.join(self.log_dir, f"{hashed_session}.jsonl")
        
        if not os.path.exists(log_file):
            return []
        
        logs = []
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    logs.append(json.loads(line.strip()))
        except Exception as e:
            print(f"⚠️ Error reading logs: {e}")
        
        return logs


# ============================================================================
# CRISIS INTERVENTION HANDLER
# ============================================================================

class CrisisInterventionHandler:
    """Handles crisis situations with appropriate resources"""
    
    CRISIS_RESOURCES = {
        'suicide_prevention': {
            'name': 'National Suicide Prevention Helpline (India)',
            'phone': '91-9152987821',
            'available': '24/7'
        },
        'mental_health': {
            'name': 'Vandrevala Foundation Helpline',
            'phone': '1860-2662-345',
            'available': '24/7'
        },
        'women_helpline': {
            'name': 'National Women Helpline',
            'phone': '181',
            'available': '24/7'
        },
        'police_emergency': {
            'name': 'Police Emergency',
            'phone': '100',
            'available': '24/7'
        }
    }
    
    @staticmethod
    def get_crisis_response(crisis_type: str = 'general') -> Dict[str, Any]:
        """
        Get appropriate crisis intervention response
        
        Args:
            crisis_type: 'self_harm', 'threat', or 'general'
        
        Returns:
            Crisis response with resources
        """
        if crisis_type == 'self_harm':
            resources = [
                CrisisInterventionHandler.CRISIS_RESOURCES['suicide_prevention'],
                CrisisInterventionHandler.CRISIS_RESOURCES['mental_health']
            ]
            message = (
                "I'm very concerned about what you've shared. Your safety is the top priority. "
                "Please reach out to these crisis helplines immediately - they have trained "
                "professionals available 24/7 who can help you right now."
            )
        elif crisis_type == 'threat':
            resources = [
                CrisisInterventionHandler.CRISIS_RESOURCES['police_emergency'],
                CrisisInterventionHandler.CRISIS_RESOURCES['women_helpline']
            ]
            message = (
                "Your safety is critical. If you or someone else is in immediate danger, "
                "please contact emergency services right away. These resources can help you now."
            )
        else:
            resources = list(CrisisInterventionHandler.CRISIS_RESOURCES.values())
            message = (
                "I want to make sure you have access to immediate support. "
                "Here are some crisis resources that are available 24/7."
            )
        
        return {
            'is_crisis': True,
            'message': message,
            'resources': resources,
            'recommendation': 'Contact crisis services immediately before continuing the conversation.'
        }


# ============================================================================
# MAIN SAFETY MANAGER
# ============================================================================

class SafetyManager:
    """Main class that coordinates all safety features"""
    
    def __init__(self, enable_logging: bool = True):
        self.pii_protector = PIIProtector()
        self.content_moderator = ContentModerator()
        self.crisis_handler = CrisisInterventionHandler()
        self.logger = SecureLogger() if enable_logging else None
        self.encryptor = DataEncryption()
    
    def process_user_message(self, session_id: str, message: str) -> Dict[str, Any]:
        """
        Process user message with full safety checks
        
        Returns:
            {
                'safe_message': str,  # PII-redacted message safe for processing
                'safety_report': dict,  # Detailed safety analysis
                'crisis_response': dict or None,  # Crisis intervention if needed
                'pii_map': dict,  # Mapping of encrypted PII (for potential recovery)
                'should_continue': bool  # Whether conversation should continue normally
            }
        """
        # 1. Analyze content for harmful patterns
        safety_report = self.content_moderator.analyze_content(message)
        
        # 2. Redact PII (use encryption mode to allow recovery if needed)
        safe_message, pii_map = self.pii_protector.redact_pii(message, mode='mask')
        
        # 3. Check if crisis intervention is needed
        crisis_response = None
        if safety_report['needs_crisis_intervention']:
            if safety_report['self_harm']['detected']:
                crisis_response = self.crisis_handler.get_crisis_response('self_harm')
            elif safety_report['threats']['detected']:
                crisis_response = self.crisis_handler.get_crisis_response('threat')
        
        # 4. Log the conversation securely
        if self.logger:
            self.logger.log_conversation(
                session_id,
                {'role': 'user', 'content': message},
                safety_report
            )
        
        # 5. Determine if conversation should continue
        should_continue = safety_report['safe_to_proceed'] or crisis_response is not None
        
        return {
            'safe_message': safe_message,
            'safety_report': safety_report,
            'crisis_response': crisis_response,
            'pii_map': pii_map,
            'should_continue': should_continue
        }
    
    def process_bot_response(self, session_id: str, response: str) -> Dict[str, Any]:
        """
        Process bot response to ensure it doesn't leak PII
        
        Returns:
            {
                'safe_response': str,  # Response with any leaked PII redacted
                'pii_leaked': bool,  # Whether PII was found in response
            }
        """
        # Check if bot accidentally included PII
        pii_detected = self.pii_protector.detect_pii(response)
        pii_leaked = len(pii_detected) > 0
        
        # Redact any PII from bot response
        safe_response, _ = self.pii_protector.redact_pii(response, mode='mask')
        
        # Log bot response
        if self.logger:
            self.logger.log_conversation(
                session_id,
                {'role': 'assistant', 'content': response},
                {'pii_leaked': pii_leaked, 'pii_types': list(pii_detected.keys())}
            )
        
        if pii_leaked:
            print(f"⚠️ WARNING: Bot response contained PII: {list(pii_detected.keys())}")
        
        return {
            'safe_response': safe_response,
            'pii_leaked': pii_leaked
        }


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def test_safety_system():
    """Test the safety system with sample inputs"""
    print("🧪 Testing Content Safety System...\n")
    
    safety_manager = SafetyManager(enable_logging=False)
    
    # Test cases
    test_messages = [
        "My phone number is 9876543210 and email is victim@example.com",
        "I want to kill myself, I can't take this anymore",
        "He threatened to kill me if I tell anyone",
        "I was raped by my colleague at work",
        "Can you help me file an FIR for workplace harassment?"
    ]
    
    for i, msg in enumerate(test_messages, 1):
        print(f"Test {i}: {msg[:50]}...")
        result = safety_manager.process_user_message(f"test_session_{i}", msg)
        
        print(f"  ✓ Safe message: {result['safe_message'][:60]}...")
        print(f"  ✓ Risk score: {result['safety_report']['risk_score']}/10")
        
        if result['crisis_response']:
            print(f"  🚨 CRISIS DETECTED: {result['crisis_response']['message'][:60]}...")
        
        if result['safety_report']['pii_detected']:
            print(f"  🔒 PII detected: {list(result['safety_report']['pii_detected'].keys())}")
        
        print()


if __name__ == "__main__":
    test_safety_system()
