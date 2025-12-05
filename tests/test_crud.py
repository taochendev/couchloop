"""
Tests for CRUD operations.
"""

import pytest
from uuid import uuid4

from app.crud.journal import journal_crud
from app.schemas.journal import JournalEntryCreate, JournalEntryUpdate
from app.core.encryption import EncryptionError


class TestJournalCRUD:
    """Test journal CRUD operations."""
    
    def test_create_entry(self, test_db, sample_entry_data):
        """Test creating a journal entry."""
        entry_data = JournalEntryCreate(**sample_entry_data)
        
        entry = journal_crud.create_entry(test_db, entry_data)
        
        assert entry.id is not None
        assert entry.encrypted_content is not None
        assert entry.encryption_nonce is not None
        assert entry.content_hash is not None
        assert entry.created_at is not None
        assert entry.updated_at is not None
        assert entry.is_deleted == False
        
        # Verify encrypted data is not plaintext
        assert entry.encrypted_content != sample_entry_data["content"]
    
    def test_get_entry(self, test_db, sample_entry_data):
        """Test retrieving a journal entry."""
        # Create entry
        entry_data = JournalEntryCreate(**sample_entry_data)
        created_entry = journal_crud.create_entry(test_db, entry_data)
        
        # Retrieve entry
        retrieved_entry = journal_crud.get_entry(test_db, created_entry.id)
        
        assert retrieved_entry is not None
        assert retrieved_entry.id == created_entry.id
        assert retrieved_entry.encrypted_content == created_entry.encrypted_content
    
    def test_get_nonexistent_entry(self, test_db):
        """Test retrieving a non-existent entry."""
        fake_id = uuid4()
        entry = journal_crud.get_entry(test_db, fake_id)
        assert entry is None
    
    def test_get_entries_pagination(self, test_db, sample_entry_data):
        """Test paginated entry retrieval."""
        # Create multiple entries
        entries = []
        for i in range(10):
            entry_data = JournalEntryCreate(
                title=f"Entry {i}",
                content=f"Content {i}",
                tags=[f"tag{i}"]
            )
            entry = journal_crud.create_entry(test_db, entry_data)
            entries.append(entry)
        
        # Test pagination
        retrieved_entries, total = journal_crud.get_entries(test_db, skip=0, limit=5)
        
        assert total == 10
        assert len(retrieved_entries) == 5
        
        # Test second page
        retrieved_entries_page2, _ = journal_crud.get_entries(test_db, skip=5, limit=5)
        assert len(retrieved_entries_page2) == 5
        
        # Ensure no overlap
        page1_ids = {entry.id for entry in retrieved_entries}
        page2_ids = {entry.id for entry in retrieved_entries_page2}
        assert page1_ids.isdisjoint(page2_ids)
    
    def test_update_entry(self, test_db, sample_entry_data):
        """Test updating a journal entry."""
        # Create entry
        entry_data = JournalEntryCreate(**sample_entry_data)
        created_entry = journal_crud.create_entry(test_db, entry_data)
        original_content_hash = created_entry.content_hash
        
        # Update entry
        update_data = JournalEntryUpdate(
            title="Updated Title",
            content="Updated content",
            tags=["updated", "test"]
        )
        updated_entry = journal_crud.update_entry(test_db, created_entry.id, update_data)
        
        assert updated_entry is not None
        assert updated_entry.id == created_entry.id
        assert updated_entry.content_hash != original_content_hash  # Content changed
        assert updated_entry.updated_at > updated_entry.created_at
    
    def test_update_nonexistent_entry(self, test_db):
        """Test updating a non-existent entry."""
        fake_id = uuid4()
        update_data = JournalEntryUpdate(content="New content")
        
        result = journal_crud.update_entry(test_db, fake_id, update_data)
        assert result is None
    
    def test_delete_entry(self, test_db, sample_entry_data):
        """Test soft deleting an entry."""
        # Create entry
        entry_data = JournalEntryCreate(**sample_entry_data)
        created_entry = journal_crud.create_entry(test_db, entry_data)
        
        # Delete entry
        success = journal_crud.delete_entry(test_db, created_entry.id)
        assert success == True
        
        # Verify entry is soft deleted (not retrievable via normal get)
        retrieved_entry = journal_crud.get_entry(test_db, created_entry.id)
        assert retrieved_entry is None
        
        # But should still exist in database with is_deleted=True
        from app.models.journal import JournalEntry
        deleted_entry = test_db.query(JournalEntry).filter(
            JournalEntry.id == created_entry.id
        ).first()
        assert deleted_entry is not None
        assert deleted_entry.is_deleted == True
    
    def test_delete_nonexistent_entry(self, test_db):
        """Test deleting a non-existent entry."""
        fake_id = uuid4()
        success = journal_crud.delete_entry(test_db, fake_id)
        assert success == False
    
    def test_decrypt_entry(self, test_db, sample_entry_data):
        """Test decrypting a journal entry."""
        # Create entry
        entry_data = JournalEntryCreate(**sample_entry_data)
        created_entry = journal_crud.create_entry(test_db, entry_data)
        
        # Decrypt entry
        decrypted_data = journal_crud.decrypt_entry(
            test_db, created_entry, "TEST", "test_client"
        )
        
        assert decrypted_data["content"] == sample_entry_data["content"]
        assert decrypted_data["title"] == sample_entry_data["title"]
        assert decrypted_data["tags"] == sample_entry_data["tags"]
        assert decrypted_data["id"] == created_entry.id
    
    def test_decrypt_entry_logs_access(self, test_db, sample_entry_data):
        """Test that decryption attempts are logged."""
        # Create entry
        entry_data = JournalEntryCreate(**sample_entry_data)
        created_entry = journal_crud.create_entry(test_db, entry_data)
        
        # Decrypt entry
        journal_crud.decrypt_entry(
            test_db, created_entry, "TEST", "test_client_123"
        )
        
        # Check that decrypt log was created
        from app.models.journal import DecryptLog
        log_entries = test_db.query(DecryptLog).filter(
            DecryptLog.entry_id == created_entry.id
        ).all()
        
        assert len(log_entries) == 1
        assert log_entries[0].access_method == "TEST"
        assert log_entries[0].success == True
        assert log_entries[0].client_identifier_hash is not None
    
    def test_entry_ordering(self, test_db):
        """Test entry ordering by different fields."""
        # Create entries with different timestamps
        import time
        entries = []
        for i in range(3):
            entry_data = JournalEntryCreate(
                title=f"Entry {i}",
                content=f"Content {i}"
            )
            entry = journal_crud.create_entry(test_db, entry_data)
            entries.append(entry)
            time.sleep(0.01)  # Small delay to ensure different timestamps
        
        # Test descending order (default)
        retrieved_desc, _ = journal_crud.get_entries(
            test_db, order_by="created_at", descending=True
        )
        assert retrieved_desc[0].created_at >= retrieved_desc[1].created_at
        assert retrieved_desc[1].created_at >= retrieved_desc[2].created_at
        
        # Test ascending order
        retrieved_asc, _ = journal_crud.get_entries(
            test_db, order_by="created_at", descending=False
        )
        assert retrieved_asc[0].created_at <= retrieved_asc[1].created_at
        assert retrieved_asc[1].created_at <= retrieved_asc[2].created_at
    
    def test_entry_with_optional_fields(self, test_db):
        """Test creating entry with only required fields."""
        entry_data = JournalEntryCreate(content="Minimal entry")
        entry = journal_crud.create_entry(test_db, entry_data)
        
        assert entry.encrypted_title is None
        assert entry.title_nonce is None
        assert entry.encrypted_tags is None
        assert entry.tags_nonce is None
        
        # Should still be able to decrypt
        decrypted_data = journal_crud.decrypt_entry(test_db, entry, "TEST")
        assert decrypted_data["content"] == "Minimal entry"
        assert decrypted_data["title"] is None
        assert decrypted_data["tags"] is None
