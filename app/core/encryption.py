"""
Encryption module for journal entries.
Provides AES-256-GCM encryption with secure key management.
"""

import os
import base64
from typing import Tuple, Optional
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidSignature

from .config import settings, get_master_key_path, ensure_key_directory


class EncryptionError(Exception):
    """Custom exception for encryption-related errors."""
    pass


class EncryptionManager:
    """Manages encryption and decryption of journal entries."""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(EncryptionManager, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self._master_key: Optional[bytes] = None
            self._aes_gcm: Optional[AESGCM] = None
            self._initialized = True
    
    def _load_or_generate_master_key(self) -> bytes:
        """Load existing master key or generate a new one."""
        key_path = get_master_key_path()
        ensure_key_directory()
        
        if key_path.exists():
            try:
                with open(key_path, 'rb') as f:
                    key_data = f.read()
                    if len(key_data) != 32:  # 256 bits
                        raise EncryptionError("Invalid master key size")
                    return key_data
            except (OSError, IOError) as e:
                raise EncryptionError(f"Failed to read master key: {e}")
        else:
            # Generate new master key
            master_key = os.urandom(32)  # 256 bits for AES-256
            try:
                # Write with restrictive permissions
                with open(key_path, 'wb') as f:
                    f.write(master_key)
                # Set file permissions to be readable only by owner
                os.chmod(key_path, 0o600)
                return master_key
            except (OSError, IOError) as e:
                raise EncryptionError(f"Failed to save master key: {e}")
    
    def get_master_key(self) -> bytes:
        """Get the master encryption key, loading it if necessary."""
        if self._master_key is None:
            self._master_key = self._load_or_generate_master_key()
        return self._master_key
    
    def get_aes_gcm(self) -> AESGCM:
        """Get AES-GCM cipher instance."""
        if self._aes_gcm is None:
            master_key = self.get_master_key()
            self._aes_gcm = AESGCM(master_key)
        return self._aes_gcm
    
    def encrypt_entry(self, plaintext: str, entry_uuid: str) -> Tuple[str, str]:
        """
        Encrypt a journal entry.
        
        Args:
            plaintext: The journal entry content to encrypt
            entry_uuid: UUID of the entry (used as associated data)
        
        Returns:
            Tuple of (base64_encrypted_data, base64_nonce)
        """
        try:
            # Convert plaintext to bytes
            plaintext_bytes = plaintext.encode('utf-8')
            
            # Generate random nonce (96 bits for GCM)
            nonce = os.urandom(12)
            
            # Use entry UUID as associated data for additional integrity
            associated_data = entry_uuid.encode('utf-8')
            
            # Encrypt using AES-GCM
            aes_gcm = self.get_aes_gcm()
            ciphertext = aes_gcm.encrypt(nonce, plaintext_bytes, associated_data)
            
            # Return base64 encoded data
            return (
                base64.b64encode(ciphertext).decode('ascii'),
                base64.b64encode(nonce).decode('ascii')
            )
        except Exception as e:
            raise EncryptionError(f"Encryption failed: {e}")
    
    def decrypt_entry(self, encrypted_data: str, nonce: str, entry_uuid: str) -> str:
        """
        Decrypt a journal entry.
        
        Args:
            encrypted_data: Base64 encoded encrypted data
            nonce: Base64 encoded nonce
            entry_uuid: UUID of the entry (used as associated data)
        
        Returns:
            Decrypted plaintext content
        """
        try:
            # Decode base64 data
            ciphertext = base64.b64decode(encrypted_data.encode('ascii'))
            nonce_bytes = base64.b64decode(nonce.encode('ascii'))
            
            # Use entry UUID as associated data
            associated_data = entry_uuid.encode('utf-8')
            
            # Decrypt using AES-GCM
            aes_gcm = self.get_aes_gcm()
            plaintext_bytes = aes_gcm.decrypt(nonce_bytes, ciphertext, associated_data)
            
            # Return decoded string
            return plaintext_bytes.decode('utf-8')
        except InvalidSignature:
            raise EncryptionError("Decryption failed: Invalid signature or corrupted data")
        except Exception as e:
            raise EncryptionError(f"Decryption failed: {e}")
    
    def verify_master_key_integrity(self) -> bool:
        """Verify that the master key can be loaded and is valid."""
        try:
            key = self.get_master_key()
            return len(key) == 32
        except EncryptionError:
            return False


# Global encryption manager instance
encryption_manager = EncryptionManager()
