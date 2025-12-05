"""
Tests for API endpoints.
"""

import pytest
from uuid import uuid4
from fastapi import status


class TestJournalAPI:
    """Test journal API endpoints."""
    
    def test_health_check(self, test_client):
        """Test health check endpoint."""
        response = test_client.get("/api/v1/journal/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "status" in data
        assert "database_connected" in data
        assert "encryption_key_valid" in data
        assert "timestamp" in data
    
    def test_create_entry(self, test_client, sample_entry_data):
        """Test creating a journal entry."""
        response = test_client.post("/api/v1/journal/entries", json=sample_entry_data)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        
        # Verify response structure
        assert "id" in data
        assert "encrypted_content" in data
        assert "encryption_nonce" in data
        assert "content_hash" in data
        assert "created_at" in data
        assert "updated_at" in data
        
        # Verify encrypted data is not plaintext
        assert data["encrypted_content"] != sample_entry_data["content"]
        assert len(data["encrypted_content"]) > 0
        assert len(data["encryption_nonce"]) > 0
    
    def test_get_entries_list(self, test_client, sample_entry_data):
        """Test getting list of entries."""
        # Create some test entries
        for i in range(3):
            entry_data = sample_entry_data.copy()
            entry_data["title"] = f"Test Entry {i}"
            entry_data["content"] = f"Content for entry {i}"
            test_client.post("/api/v1/journal/entries", json=entry_data)
        
        # Get entries list
        response = test_client.get("/api/v1/journal/entries")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "entries" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        assert data["total"] >= 3
        assert len(data["entries"]) >= 3
    
    def test_get_single_entry(self, test_client, sample_entry_data):
        """Test getting a single entry by ID."""
        # Create an entry
        create_response = test_client.post("/api/v1/journal/entries", json=sample_entry_data)
        created_entry = create_response.json()
        entry_id = created_entry["id"]
        
        # Get the entry
        response = test_client.get(f"/api/v1/journal/entries/{entry_id}")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == entry_id
        assert "encrypted_content" in data
    
    def test_get_nonexistent_entry(self, test_client):
        """Test getting a non-existent entry."""
        fake_id = str(uuid4())
        response = test_client.get(f"/api/v1/journal/entries/{fake_id}")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
    
    def test_update_entry(self, test_client, sample_entry_data):
        """Test updating a journal entry."""
        # Create an entry
        create_response = test_client.post("/api/v1/journal/entries", json=sample_entry_data)
        created_entry = create_response.json()
        entry_id = created_entry["id"]
        
        # Update the entry
        update_data = {
            "title": "Updated Title",
            "content": "Updated content for the journal entry"
        }
        response = test_client.put(f"/api/v1/journal/entries/{entry_id}", json=update_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == entry_id
        
        # Verify content was re-encrypted (different from original)
        assert data["encrypted_content"] != created_entry["encrypted_content"]
    
    def test_update_nonexistent_entry(self, test_client):
        """Test updating a non-existent entry."""
        fake_id = str(uuid4())
        update_data = {"content": "New content"}
        
        response = test_client.put(f"/api/v1/journal/entries/{fake_id}", json=update_data)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
    
    def test_delete_entry(self, test_client, sample_entry_data):
        """Test soft deleting an entry."""
        # Create an entry
        create_response = test_client.post("/api/v1/journal/entries", json=sample_entry_data)
        created_entry = create_response.json()
        entry_id = created_entry["id"]
        
        # Delete the entry
        response = test_client.delete(f"/api/v1/journal/entries/{entry_id}")
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        
        # Verify entry is no longer accessible
        get_response = test_client.get(f"/api/v1/journal/entries/{entry_id}")
        assert get_response.status_code == status.HTTP_404_NOT_FOUND
    
    def test_delete_nonexistent_entry(self, test_client):
        """Test deleting a non-existent entry."""
        fake_id = str(uuid4())
        response = test_client.delete(f"/api/v1/journal/entries/{fake_id}")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
    
    def test_decrypt_entries_without_access_key(self, test_client, sample_entry_data):
        """Test decryption without proper access key configuration."""
        # Create an entry
        create_response = test_client.post("/api/v1/journal/entries", json=sample_entry_data)
        created_entry = create_response.json()
        entry_id = created_entry["id"]
        
        # Try to decrypt without access key configured
        decrypt_data = {
            "access_key": "invalid_key",
            "entry_ids": [entry_id]
        }
        response = test_client.post("/api/v1/journal/decrypt", json=decrypt_data)
        
        # Should fail because access key is not configured in test environment
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    
    def test_decrypt_entries_with_valid_key(self, authenticated_client, sample_entry_data):
        """Test decryption with valid access key."""
        test_client, access_key = authenticated_client
        
        # Create an entry
        create_response = test_client.post("/api/v1/journal/entries", json=sample_entry_data)
        created_entry = create_response.json()
        entry_id = created_entry["id"]
        
        # Decrypt the entry
        decrypt_data = {
            "access_key": access_key,
            "entry_ids": [entry_id]
        }
        response = test_client.post("/api/v1/journal/decrypt", json=decrypt_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "entries" in data
        assert "failed_entries" in data
        assert len(data["entries"]) == 1
        assert len(data["failed_entries"]) == 0
        
        decrypted_entry = data["entries"][0]
        assert decrypted_entry["content"] == sample_entry_data["content"]
        assert decrypted_entry["title"] == sample_entry_data["title"]
        assert decrypted_entry["tags"] == sample_entry_data["tags"]
    
    def test_decrypt_entries_with_invalid_key(self, authenticated_client, sample_entry_data):
        """Test decryption with invalid access key."""
        test_client, _ = authenticated_client
        
        # Create an entry
        create_response = test_client.post("/api/v1/journal/entries", json=sample_entry_data)
        created_entry = create_response.json()
        entry_id = created_entry["id"]
        
        # Try to decrypt with wrong access key
        decrypt_data = {
            "access_key": "wrong_key",
            "entry_ids": [entry_id]
        }
        response = test_client.post("/api/v1/journal/decrypt", json=decrypt_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_pagination(self, test_client, sample_entry_data):
        """Test pagination parameters."""
        # Create multiple entries
        for i in range(25):
            entry_data = sample_entry_data.copy()
            entry_data["title"] = f"Entry {i:02d}"
            test_client.post("/api/v1/journal/entries", json=entry_data)
        
        # Test first page
        response = test_client.get("/api/v1/journal/entries?page=1&size=10")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data["entries"]) == 10
        assert data["page"] == 1
        assert data["size"] == 10
        assert data["has_next"] == True
        assert data["has_prev"] == False
        
        # Test second page
        response = test_client.get("/api/v1/journal/entries?page=2&size=10")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["page"] == 2
        assert data["has_prev"] == True
    
    def test_invalid_pagination_parameters(self, test_client):
        """Test invalid pagination parameters."""
        # Test invalid page number
        response = test_client.get("/api/v1/journal/entries?page=0")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        
        # Test invalid size
        response = test_client.get("/api/v1/journal/entries?size=0")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        
        response = test_client.get("/api/v1/journal/entries?size=101")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
    
    def test_input_validation(self, test_client):
        """Test input validation for entry creation."""
        # Test missing content
        response = test_client.post("/api/v1/journal/entries", json={"title": "Test"})
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        
        # Test empty content
        response = test_client.post("/api/v1/journal/entries", json={"content": ""})
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        
        # Test too many tags
        response = test_client.post("/api/v1/journal/entries", json={
            "content": "Test content",
            "tags": [f"tag{i}" for i in range(25)]
        })
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
