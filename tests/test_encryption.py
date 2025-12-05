"""
Tests for encryption functionality.
"""

import pytest
import tempfile
from pathlib import Path
from uuid import uuid4

from app.core.encryption import EncryptionManager, EncryptionError


class TestEncryptionManager:
    """Test encryption manager functionality."""
    
    def test_encryption_decryption_cycle(self, temp_dir):
        """Test complete encryption/decryption cycle."""
        # Setup encryption manager with test key path
        manager = EncryptionManager()
        manager._master_key = None  # Reset to force key generation
        
        # Override key path for testing
        original_key_path = manager._load_or_generate_master_key
        test_key_path = temp_dir / "test_master.key"
        
        def mock_load_or_generate():
            if test_key_path.exists():
                with open(test_key_path, 'rb') as f:
                    return f.read()
            else:
                import os
                key = os.urandom(32)
                with open(test_key_path, 'wb') as f:
                    f.write(key)
                return key
        
        manager._load_or_generate_master_key = mock_load_or_generate
        
        # Test data
        plaintext = "This is a secret journal entry!"
        entry_uuid = str(uuid4())
        
        # Encrypt
        encrypted_data, nonce = manager.encrypt_entry(plaintext, entry_uuid)
        
        # Verify encrypted data is different from plaintext
        assert encrypted_data != plaintext
        assert len(encrypted_data) > 0
        assert len(nonce) > 0
        
        # Decrypt
        decrypted_text = manager.decrypt_entry(encrypted_data, nonce, entry_uuid)
        
        # Verify decryption
        assert decrypted_text == plaintext
    
    def test_encryption_with_different_uuids(self, temp_dir):
        """Test that same content with different UUIDs produces different ciphertext."""
        manager = EncryptionManager()
        manager._master_key = None
        
        # Setup test key
        test_key_path = temp_dir / "test_master2.key"
        def mock_load_or_generate():
            if test_key_path.exists():
                with open(test_key_path, 'rb') as f:
                    return f.read()
            else:
                import os
                key = os.urandom(32)
                with open(test_key_path, 'wb') as f:
                    f.write(key)
                return key
        
        manager._load_or_generate_master_key = mock_load_or_generate
        
        plaintext = "Same content"
        uuid1 = str(uuid4())
        uuid2 = str(uuid4())
        
        # Encrypt same content with different UUIDs
        encrypted1, nonce1 = manager.encrypt_entry(plaintext, uuid1)
        encrypted2, nonce2 = manager.encrypt_entry(plaintext, uuid2)
        
        # Should produce different ciphertext
        assert encrypted1 != encrypted2
        assert nonce1 != nonce2
        
        # But both should decrypt correctly
        decrypted1 = manager.decrypt_entry(encrypted1, nonce1, uuid1)
        decrypted2 = manager.decrypt_entry(encrypted2, nonce2, uuid2)
        
        assert decrypted1 == plaintext
        assert decrypted2 == plaintext
    
    def test_decryption_with_wrong_uuid_fails(self, temp_dir):
        """Test that decryption fails with wrong UUID."""
        manager = EncryptionManager()
        manager._master_key = None
        
        # Setup test key
        test_key_path = temp_dir / "test_master3.key"
        def mock_load_or_generate():
            import os
            key = os.urandom(32)
            with open(test_key_path, 'wb') as f:
                f.write(key)
            return key
        
        manager._load_or_generate_master_key = mock_load_or_generate
        
        plaintext = "Secret content"
        correct_uuid = str(uuid4())
        wrong_uuid = str(uuid4())
        
        # Encrypt with correct UUID
        encrypted_data, nonce = manager.encrypt_entry(plaintext, correct_uuid)
        
        # Try to decrypt with wrong UUID - should fail
        with pytest.raises(EncryptionError):
            manager.decrypt_entry(encrypted_data, nonce, wrong_uuid)
    
    def test_master_key_persistence(self, temp_dir):
        """Test that master key is persisted and reused."""
        test_key_path = temp_dir / "test_master4.key"
        
        # Create first manager instance
        manager1 = EncryptionManager()
        def mock_load_or_generate1():
            if test_key_path.exists():
                with open(test_key_path, 'rb') as f:
                    return f.read()
            else:
                import os
                key = os.urandom(32)
                with open(test_key_path, 'wb') as f:
                    f.write(key)
                return key
        manager1._load_or_generate_master_key = mock_load_or_generate1
        
        # Encrypt some data
        plaintext = "Test persistence"
        entry_uuid = str(uuid4())
        encrypted_data, nonce = manager1.encrypt_entry(plaintext, entry_uuid)
        
        # Create second manager instance (should use same key)
        manager2 = EncryptionManager()
        manager2._load_or_generate_master_key = mock_load_or_generate1
        
        # Should be able to decrypt with second instance
        decrypted_text = manager2.decrypt_entry(encrypted_data, nonce, entry_uuid)
        assert decrypted_text == plaintext
    
    def test_key_integrity_verification(self, temp_dir):
        """Test master key integrity verification."""
        manager = EncryptionManager()
        manager._master_key = None
        
        test_key_path = temp_dir / "test_master5.key"
        def mock_load_or_generate():
            import os
            key = os.urandom(32)
            with open(test_key_path, 'wb') as f:
                f.write(key)
            return key
        
        manager._load_or_generate_master_key = mock_load_or_generate
        
        # Should verify as valid
        assert manager.verify_master_key_integrity() == True
        
        # Test with invalid key
        manager._master_key = b"invalid_key"
        assert manager.verify_master_key_integrity() == False
