"""
Secure Evidence Vault System
=============================
Handles secure storage, encryption, and management of evidence files (images/videos)
uploaded by victims in the legal aid chatbot.

Features:
1. File Encryption (AES-256 via Fernet)
2. Secure Storage with access control
3. Metadata protection and anonymization
4. File integrity verification (SHA-256 hashing)
5. Automatic file type validation
6. Secure file retrieval with authentication
7. Audit logging for all file operations
"""

import os
import hashlib
import json
import mimetypes
from datetime import datetime
from typing import Dict, List, Optional, Tuple, BinaryIO
from pathlib import Path
import secrets
import shutil

from cryptography.fernet import Fernet
import base64


# ============================================================================
# CONFIGURATION
# ============================================================================

class VaultConfig:
    """Configuration for the secure vault"""
    
    # Allowed file types
    ALLOWED_IMAGE_TYPES = {
        'image/jpeg', 'image/jpg', 'image/png', 'image/gif', 
        'image/webp', 'image/bmp', 'image/heic'
    }
    
    ALLOWED_VIDEO_TYPES = {
        'video/mp4', 'video/mpeg', 'video/quicktime', 'video/x-msvideo',
        'video/x-matroska', 'video/webm', 'video/3gpp'
    }
    
    ALLOWED_DOCUMENT_TYPES = {
        'application/pdf', 'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    }
    
    # File size limits (in bytes)
    MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB
    MAX_VIDEO_SIZE = 100 * 1024 * 1024  # 100 MB
    MAX_DOCUMENT_SIZE = 5 * 1024 * 1024  # 5 MB
    
    # Vault directory structure
    VAULT_BASE_DIR = os.path.join(os.path.dirname(__file__), '..', 'secure_vault')
    ENCRYPTED_FILES_DIR = os.path.join(VAULT_BASE_DIR, 'encrypted')
    METADATA_DIR = os.path.join(VAULT_BASE_DIR, 'metadata')
    AUDIT_LOG_DIR = os.path.join(VAULT_BASE_DIR, 'audit_logs')
    
    # Encryption settings
    ENCRYPTION_KEY_FILE = os.path.join(VAULT_BASE_DIR, '.vault_key')
    SALT_SIZE = 32  # bytes
    KEY_ITERATIONS = 100000


# ============================================================================
# ENCRYPTION MANAGER
# ============================================================================

class VaultEncryption:
    """Handles all encryption/decryption operations for the vault"""
    
    def __init__(self, master_key: Optional[bytes] = None):
        """
        Initialize encryption manager
        
        Args:
            master_key: Optional master key. If not provided, will load or generate one.
        """
        if master_key:
            self.master_key = master_key
        else:
            self.master_key = self._load_or_generate_master_key()
        
        self.cipher = Fernet(self.master_key)
    
    @staticmethod
    def _load_or_generate_master_key() -> bytes:
        """Load existing master key or generate a new one"""
        # 1. Check environment variable (Best Practice for Production)
        env_key = os.getenv('VAULT_MASTER_KEY')
        if env_key:
            print("🔑 Loaded vault key from environment variable")
            return env_key.encode() if isinstance(env_key, str) else env_key

        # 2. Check local key file (Fallback / specific to dev)
        key_file = VaultConfig.ENCRYPTION_KEY_FILE
        
        # Create vault directory if it doesn't exist
        os.makedirs(os.path.dirname(key_file), exist_ok=True)
        
        if os.path.exists(key_file):
            # Load existing key
            with open(key_file, 'rb') as f:
                key = f.read()
            print("🔑 Loaded existing vault encryption key from file")
            return key
        else:
            # Generate new key
            key = Fernet.generate_key()
            
            # Save key with restricted permissions
            with open(key_file, 'wb') as f:
                f.write(key)
            
            # Set file permissions (read/write for owner only)
            try:
                os.chmod(key_file, 0o600)
            except Exception as e:
                print(f"⚠️ Could not set file permissions: {e}")
            
            print("🔑 Generated new vault encryption key")
            return key
    
    def encrypt_file(self, file_data: bytes) -> bytes:
        """Encrypt file data"""
        return self.cipher.encrypt(file_data)
    
    def decrypt_file(self, encrypted_data: bytes) -> bytes:
        """Decrypt file data"""
        return self.cipher.decrypt(encrypted_data)
    
    @staticmethod
    def generate_file_hash(file_data: bytes) -> str:
        """Generate SHA-256 hash of file for integrity verification"""
        return hashlib.sha256(file_data).hexdigest()
    
    @staticmethod
    def generate_secure_filename() -> str:
        """Generate a cryptographically secure random filename"""
        return secrets.token_hex(16)  # 32 character hex string


# ============================================================================
# FILE VALIDATOR
# ============================================================================

class FileValidator:
    """Validates uploaded files for security"""
    
    @staticmethod
    def validate_file_type(file_data: bytes, filename: str) -> Tuple[bool, str, str]:
        """
        Validate file type and size
        
        Returns:
            (is_valid, file_category, mime_type)
        """
        # Detect MIME type
        mime_type, _ = mimetypes.guess_type(filename)
        
        if not mime_type:
            # Try to detect from file content
            mime_type = FileValidator._detect_mime_from_content(file_data)
        
        # Validate against allowed types
        if mime_type in VaultConfig.ALLOWED_IMAGE_TYPES:
            category = 'image'
            max_size = VaultConfig.MAX_IMAGE_SIZE
        elif mime_type in VaultConfig.ALLOWED_VIDEO_TYPES:
            category = 'video'
            max_size = VaultConfig.MAX_VIDEO_SIZE
        elif mime_type in VaultConfig.ALLOWED_DOCUMENT_TYPES:
            category = 'document'
            max_size = VaultConfig.MAX_DOCUMENT_SIZE
        else:
            return False, 'unknown', mime_type or 'unknown'
        
        # Check file size
        if len(file_data) > max_size:
            return False, category, mime_type
        
        return True, category, mime_type
    
    @staticmethod
    def _detect_mime_from_content(file_data: bytes) -> Optional[str]:
        """Detect MIME type from file content (magic bytes)"""
        if len(file_data) < 12:
            return None
        
        # Check magic bytes
        magic_bytes = file_data[:12]
        
        # JPEG
        if magic_bytes[:3] == b'\xff\xd8\xff':
            return 'image/jpeg'
        
        # PNG
        if magic_bytes[:8] == b'\x89PNG\r\n\x1a\n':
            return 'image/png'
        
        # GIF
        if magic_bytes[:6] in (b'GIF87a', b'GIF89a'):
            return 'image/gif'
        
        # PDF
        if magic_bytes[:5] == b'%PDF-':
            return 'application/pdf'
        
        # MP4
        if magic_bytes[4:8] == b'ftyp':
            return 'video/mp4'
        
        # WebP
        if magic_bytes[:4] == b'RIFF' and magic_bytes[8:12] == b'WEBP':
            return 'image/webp'
        
        return None
    
    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Sanitize filename to prevent path traversal attacks"""
        # Remove any directory components
        filename = os.path.basename(filename)
        
        # Remove potentially dangerous characters
        safe_chars = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-')
        sanitized = ''.join(c if c in safe_chars else '_' for c in filename)
        
        # Limit length
        if len(sanitized) > 255:
            name, ext = os.path.splitext(sanitized)
            sanitized = name[:250] + ext
        
        return sanitized


# ============================================================================
# AUDIT LOGGER
# ============================================================================

class VaultAuditLogger:
    """Logs all vault operations for security auditing"""
    
    def __init__(self):
        os.makedirs(VaultConfig.AUDIT_LOG_DIR, exist_ok=True)
        self.log_file = os.path.join(
            VaultConfig.AUDIT_LOG_DIR,
            f"audit_{datetime.now().strftime('%Y%m')}.jsonl"
        )
    
    def log_operation(self, operation: str, session_id: str, file_id: str, 
                     details: Dict = None, success: bool = True):
        """Log a vault operation"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'operation': operation,
            'session_id': hashlib.sha256(session_id.encode()).hexdigest()[:16],
            'file_id': file_id,
            'success': success,
            'details': details or {}
        }
        
        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(log_entry) + '\n')
        except Exception as e:
            print(f"⚠️ Failed to write audit log: {e}")


# ============================================================================
# SECURE VAULT MANAGER
# ============================================================================

class SecureVault:
    """Main class for managing the secure evidence vault"""
    
    def __init__(self):
        # Initialize components
        self.encryption = VaultEncryption()
        self.validator = FileValidator()
        self.audit_logger = VaultAuditLogger()
        
        # Create directory structure
        self._initialize_vault_structure()
        
        print("🔐 Secure Evidence Vault initialized")
    
    def _initialize_vault_structure(self):
        """Create vault directory structure"""
        directories = [
            VaultConfig.VAULT_BASE_DIR,
            VaultConfig.ENCRYPTED_FILES_DIR,
            VaultConfig.METADATA_DIR,
            VaultConfig.AUDIT_LOG_DIR
        ]
        
        for directory in directories:
            os.makedirs(directory, exist_ok=True)
            
            # Set directory permissions (owner only)
            try:
                os.chmod(directory, 0o700)
            except Exception as e:
                print(f"⚠️ Could not set directory permissions for {directory}: {e}")
    
    def store_evidence(self, session_id: str, file_data: bytes, 
                      original_filename: str, description: str = "") -> Dict:
        """
        Store evidence file securely
        
        Args:
            session_id: User session identifier
            file_data: Raw file bytes
            original_filename: Original filename
            description: Optional description of the evidence
        
        Returns:
            Dictionary with file_id and storage details
        """
        try:
            # 1. Validate file
            is_valid, category, mime_type = self.validator.validate_file_type(
                file_data, original_filename
            )
            
            if not is_valid:
                self.audit_logger.log_operation(
                    'STORE_FAILED', session_id, 'N/A',
                    {'reason': 'Invalid file type or size', 'mime_type': mime_type},
                    success=False
                )
                return {
                    'success': False,
                    'error': f'Invalid file type ({mime_type}) or file too large'
                }
            
            # 2. Generate secure file ID
            file_id = self.encryption.generate_secure_filename()
            
            # 3. Calculate file hash (before encryption)
            original_hash = self.encryption.generate_file_hash(file_data)
            
            # 4. Encrypt file data
            encrypted_data = self.encryption.encrypt_file(file_data)
            
            # 5. Save encrypted file
            encrypted_file_path = os.path.join(
                VaultConfig.ENCRYPTED_FILES_DIR,
                f"{file_id}.enc"
            )
            
            with open(encrypted_file_path, 'wb') as f:
                f.write(encrypted_data)
            
            # Set file permissions
            try:
                os.chmod(encrypted_file_path, 0o600)
            except Exception as e:
                print(f"⚠️ Could not set file permissions: {e}")
            
            # 6. Create metadata
            metadata = {
                'file_id': file_id,
                'session_id_hash': hashlib.sha256(session_id.encode()).hexdigest()[:16],
                'original_filename': self.validator.sanitize_filename(original_filename),
                'category': category,
                'mime_type': mime_type,
                'file_size': len(file_data),
                'encrypted_size': len(encrypted_data),
                'original_hash': original_hash,
                'description': description,
                'upload_timestamp': datetime.now().isoformat(),
                'access_count': 0,
                'last_accessed': None
            }
            
            # 7. Save metadata
            metadata_path = os.path.join(
                VaultConfig.METADATA_DIR,
                f"{file_id}.json"
            )
            
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2)
            
            # 8. Log operation
            self.audit_logger.log_operation(
                'STORE_SUCCESS', session_id, file_id,
                {
                    'category': category,
                    'size': len(file_data),
                    'mime_type': mime_type
                }
            )
            
            print(f"✅ Evidence stored securely: {file_id} ({category})")
            
            return {
                'success': True,
                'file_id': file_id,
                'category': category,
                'size': len(file_data),
                'upload_time': metadata['upload_timestamp']
            }
            
        except Exception as e:
            self.audit_logger.log_operation(
                'STORE_ERROR', session_id, 'N/A',
                {'error': str(e)},
                success=False
            )
            print(f"❌ Error storing evidence: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def retrieve_evidence(self, session_id: str, file_id: str) -> Dict:
        """
        Retrieve and decrypt evidence file
        
        Args:
            session_id: User session identifier (for access control)
            file_id: File identifier
        
        Returns:
            Dictionary with file data and metadata
        """
        try:
            # 1. Load metadata
            metadata_path = os.path.join(
                VaultConfig.METADATA_DIR,
                f"{file_id}.json"
            )
            
            if not os.path.exists(metadata_path):
                self.audit_logger.log_operation(
                    'RETRIEVE_FAILED', session_id, file_id,
                    {'reason': 'File not found'},
                    success=False
                )
                return {
                    'success': False,
                    'error': 'File not found'
                }
            
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            # 2. Verify session access (basic check - enhance for production)
            session_hash = hashlib.sha256(session_id.encode()).hexdigest()[:16]
            if metadata['session_id_hash'] != session_hash:
                self.audit_logger.log_operation(
                    'RETRIEVE_DENIED', session_id, file_id,
                    {'reason': 'Access denied - session mismatch'},
                    success=False
                )
                return {
                    'success': False,
                    'error': 'Access denied'
                }
            
            # 3. Load encrypted file
            encrypted_file_path = os.path.join(
                VaultConfig.ENCRYPTED_FILES_DIR,
                f"{file_id}.enc"
            )
            
            if not os.path.exists(encrypted_file_path):
                return {
                    'success': False,
                    'error': 'Encrypted file not found'
                }
            
            with open(encrypted_file_path, 'rb') as f:
                encrypted_data = f.read()
            
            # 4. Decrypt file
            decrypted_data = self.encryption.decrypt_file(encrypted_data)
            
            # 5. Verify integrity
            current_hash = self.encryption.generate_file_hash(decrypted_data)
            if current_hash != metadata['original_hash']:
                self.audit_logger.log_operation(
                    'RETRIEVE_FAILED', session_id, file_id,
                    {'reason': 'File integrity check failed'},
                    success=False
                )
                return {
                    'success': False,
                    'error': 'File integrity verification failed'
                }
            
            # 6. Update access metadata
            metadata['access_count'] += 1
            metadata['last_accessed'] = datetime.now().isoformat()
            
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2)
            
            # 7. Log operation
            self.audit_logger.log_operation(
                'RETRIEVE_SUCCESS', session_id, file_id,
                {'access_count': metadata['access_count']}
            )
            
            print(f"✅ Evidence retrieved: {file_id}")
            
            return {
                'success': True,
                'file_data': decrypted_data,
                'metadata': metadata
            }
            
        except Exception as e:
            self.audit_logger.log_operation(
                'RETRIEVE_ERROR', session_id, file_id,
                {'error': str(e)},
                success=False
            )
            print(f"❌ Error retrieving evidence: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def list_session_evidence(self, session_id: str) -> List[Dict]:
        """
        List all evidence files for a session
        
        Args:
            session_id: User session identifier
        
        Returns:
            List of metadata dictionaries
        """
        session_hash = hashlib.sha256(session_id.encode()).hexdigest()[:16]
        evidence_list = []
        
        try:
            # Scan metadata directory
            for filename in os.listdir(VaultConfig.METADATA_DIR):
                if filename.endswith('.json'):
                    metadata_path = os.path.join(VaultConfig.METADATA_DIR, filename)
                    
                    with open(metadata_path, 'r', encoding='utf-8') as f:
                        metadata = json.load(f)
                    
                    # Check if belongs to this session
                    if metadata.get('session_id_hash') == session_hash:
                        # Return safe metadata (without sensitive details)
                        evidence_list.append({
                            'file_id': metadata['file_id'],
                            'original_filename': metadata['original_filename'],
                            'category': metadata['category'],
                            'file_size': metadata['file_size'],
                            'upload_timestamp': metadata['upload_timestamp'],
                            'description': metadata.get('description', '')
                        })
            
            self.audit_logger.log_operation(
                'LIST_SUCCESS', session_id, 'N/A',
                {'count': len(evidence_list)}
            )
            
            return evidence_list
            
        except Exception as e:
            print(f"❌ Error listing evidence: {e}")
            return []
    
    def delete_evidence(self, session_id: str, file_id: str) -> Dict:
        """
        Securely delete evidence file
        
        Args:
            session_id: User session identifier
            file_id: File identifier
        
        Returns:
            Dictionary with deletion status
        """
        try:
            # 1. Load metadata to verify ownership
            metadata_path = os.path.join(
                VaultConfig.METADATA_DIR,
                f"{file_id}.json"
            )
            
            if not os.path.exists(metadata_path):
                return {
                    'success': False,
                    'error': 'File not found'
                }
            
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            # 2. Verify session access
            session_hash = hashlib.sha256(session_id.encode()).hexdigest()[:16]
            if metadata['session_id_hash'] != session_hash:
                self.audit_logger.log_operation(
                    'DELETE_DENIED', session_id, file_id,
                    {'reason': 'Access denied'},
                    success=False
                )
                return {
                    'success': False,
                    'error': 'Access denied'
                }
            
            # 3. Delete encrypted file
            encrypted_file_path = os.path.join(
                VaultConfig.ENCRYPTED_FILES_DIR,
                f"{file_id}.enc"
            )
            
            if os.path.exists(encrypted_file_path):
                # Secure deletion (overwrite before delete)
                self._secure_delete_file(encrypted_file_path)
            
            # 4. Delete metadata
            if os.path.exists(metadata_path):
                os.remove(metadata_path)
            
            # 5. Log operation
            self.audit_logger.log_operation(
                'DELETE_SUCCESS', session_id, file_id,
                {'category': metadata.get('category')}
            )
            
            print(f"✅ Evidence deleted securely: {file_id}")
            
            return {
                'success': True,
                'message': 'Evidence deleted successfully'
            }
            
        except Exception as e:
            self.audit_logger.log_operation(
                'DELETE_ERROR', session_id, file_id,
                {'error': str(e)},
                success=False
            )
            print(f"❌ Error deleting evidence: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    @staticmethod
    def _secure_delete_file(file_path: str):
        """Securely delete a file by overwriting before deletion"""
        try:
            # Get file size
            file_size = os.path.getsize(file_path)
            
            # Overwrite with random data
            with open(file_path, 'wb') as f:
                f.write(os.urandom(file_size))
            
            # Delete file
            os.remove(file_path)
            
        except Exception as e:
            print(f"⚠️ Secure delete failed: {e}")
            # Fallback to normal delete
            if os.path.exists(file_path):
                os.remove(file_path)


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def test_secure_vault():
    """Test the secure vault system"""
    print("🧪 Testing Secure Evidence Vault...\n")
    
    vault = SecureVault()
    test_session = "test_session_123"
    
    # Test 1: Store a test image
    print("Test 1: Storing evidence...")
    test_data = b"This is test image data" + os.urandom(1000)
    
    result = vault.store_evidence(
        session_id=test_session,
        file_data=test_data,
        original_filename="evidence_photo.jpg",
        description="Test evidence photo"
    )
    
    if result['success']:
        print(f"✅ Stored successfully: {result['file_id']}\n")
        file_id = result['file_id']
        
        # Test 2: Retrieve the file
        print("Test 2: Retrieving evidence...")
        retrieve_result = vault.retrieve_evidence(test_session, file_id)
        
        if retrieve_result['success']:
            print(f"✅ Retrieved successfully")
            print(f"   File size: {len(retrieve_result['file_data'])} bytes")
            print(f"   Integrity: {'✅ Verified' if retrieve_result['file_data'] == test_data else '❌ Failed'}\n")
        
        # Test 3: List evidence
        print("Test 3: Listing evidence...")
        evidence_list = vault.list_session_evidence(test_session)
        print(f"✅ Found {len(evidence_list)} evidence file(s)\n")
        
        # Test 4: Delete evidence
        print("Test 4: Deleting evidence...")
        delete_result = vault.delete_evidence(test_session, file_id)
        
        if delete_result['success']:
            print(f"✅ Deleted successfully\n")
    else:
        print(f"❌ Storage failed: {result.get('error')}\n")
    
    print("🎉 Vault testing complete!")


if __name__ == "__main__":
    test_secure_vault()
